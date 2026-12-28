"""DECISION AGENT: builds tomorrow's schedule.

This is deliberately plain code + SQL (not an LLM): scheduling must be exact and repeatable.
Each outcome gets a one-line reason. Slots freed by cancellations/reschedules are given to the
waiting list; if a slot is full we offer the nearest free one; anything unclear goes to a human.
"""
from app import guards, harness
from app.agents.common import Talk, escalate
from app.db import pg


def _backfill_text(bf, freed_slot) -> str:
    if bf:
        return (f" Freed {freed_slot} slot given to waiting-list #{bf['rank']} {bf['customer']} "
                f"(technician {bf['technician']}).")
    return f" Freed {freed_slot} slot; no waiting-list customer wanted it." if freed_slot else ""


def decide_node(state: dict) -> dict:
    ctx, d = state["visit"], state.get("details") or {}
    vid, key, lang = state["visit_id"], state.get("dtmf_input"), state["lang"]
    said = state.get("last_text")
    t = Talk(lang, state["call_id"])
    intent = d.get("intent")

    # --- cancel: pressed 2, or said so (even after pressing 1) -----------------------------
    if key == "2" or intent == "cancel":
        res = pg.cancel_and_backfill(vid)
        if key == "2":
            why = "Customer pressed 2 to cancel."
        elif key in ("1", "3"):
            why = f"Customer pressed {key} but then said '{said}'; the spoken cancel overrides the key."
        else:
            why = f"Customer said '{said}' and cancelled."
        t.agent("cancelled")
        return {"decision": "cancel_and_backfill", "requires_human": False, "transcript": t.lines,
                "reason": why + _backfill_text(res["backfill"], res["freed_slot"])}

    wanted = d.get("preferred_slot")
    reschedule = key == "3" or intent == "reschedule" or bool(wanted and wanted != ctx["time_slot"])

    # --- confirm as booked -------------------------------------------------------------------
    if not reschedule or wanted == ctx["time_slot"]:
        pg.confirm_visit(vid, d)
        t.agent("confirmed", slot=ctx["time_slot"], tech=ctx["technician_name"])
        saved = ", ".join(x for x in (d.get("appliance_problem"), d.get("address_landmark")) if x) or "no extra details"
        return {"decision": "confirm", "requires_human": False, "transcript": t.lines,
                "reason": f"Customer confirmed; kept {ctx['time_slot']} with {ctx['technician_name']}. "
                          f"Saved: {saved}."}

    # --- reschedule -----------------------------------------------------------------------------
    if not wanted:   # guarded earlier by the Detail agent; kept as a safe fallback
        return escalate(t, state, "Reschedule requested but no usable time slot was given.")

    res = pg.move_visit(vid, wanted)
    if res:
        t.agent("rescheduled", slot=wanted, tech=res["technician"])
        return {"decision": "reschedule", "requires_human": False, "transcript": t.lines,
                "reason": f"Moved from {ctx['time_slot']} to requested {wanted} with {res['technician']}."
                          + _backfill_text(res["backfill"], res["old_slot"])}

    # Requested slot is full: offer the nearest free one.
    alt = pg.nearest_free_slot(ctx["scheduled_date"], wanted, vid, current=ctx["time_slot"])
    if alt is None:
        return escalate(t, state, f"Requested slot {wanted} is full and no other slot is free tomorrow; "
                                  f"a person must offer another day.")
    t.agent("offer_alt", wanted=wanted, alt=alt)
    answer = harness.get(state["call_id"]).speak()
    t.customer(answer)
    if not guards.says_yes(answer):
        return escalate(t, state, f"Requested slot {wanted} was full; customer did not accept the nearest "
                                  f"free slot {alt} (answer: '{answer or 'silence'}').")
    res = pg.move_visit(vid, alt)
    if res is None:   # someone else took it in the meantime; the DB constraint protected us
        return escalate(t, state, f"Slot {alt} was taken while confirming; a person must re-offer a slot.")
    t.agent("rescheduled", slot=alt, tech=res["technician"])
    return {"decision": "reschedule", "requires_human": False, "transcript": t.lines,
            "reason": f"Requested {wanted} was full; customer accepted nearest free slot {alt} "
                      f"with {res['technician']}." + _backfill_text(res["backfill"], res["old_slot"])}
