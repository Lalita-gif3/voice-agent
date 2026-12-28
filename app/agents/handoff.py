"""HUMAN HANDOFF and wrap-up nodes.

log_escalation  - runs ONCE: records the case in MongoDB so operators can find it.
human_handoff   - pauses the whole graph with interrupt(). The paused state lives in PostgreSQL
                  (the checkpointer), so it survives a restart. A supervisor resumes it with
                  Command(resume={...}). Anything after interrupt() runs only after the resume,
                  which is why no database writes are placed above it.
finalize        - saves the transcript (and the decision log for automatic outcomes).

Guardrail: the supervisor's answer is validated (action must be one of the allowed options, the
note is cleaned and redacted) before it can change anything.
"""
from langgraph.types import interrupt

from app import harness, security
from app.db import mongo, pg

OPTIONS = ["confirm_original", "cancel_and_backfill", "callback", "dispatch_priority"]


def _decision_event(state: dict) -> None:
    harness.notify(state["call_id"], "decision", decision=state["decision"], reason=state["reason"],
                   requires_human=state.get("requires_human", False), urgent=state.get("urgent", False),
                   rag=state.get("rag_result"), details=state.get("details"))


def log_escalation_node(state: dict) -> dict:
    mongo.save_transcript(state["call_id"], state["visit_id"], state["lang"], state["transcript"], state["reason"])
    mongo.log_decision(state["call_id"], state["visit_id"], state["visit"]["customer_id"], state["decision"],
                       state["reason"], requires_human=True, urgent=state.get("urgent", False),
                       details=state.get("details"), rag=state.get("rag_result"))
    _decision_event(state)
    harness.notify(state["call_id"], "handoff", state["reason"], urgent=state.get("urgent", False), options=OPTIONS)
    return {}


def human_handoff_node(state: dict) -> dict:
    resolution = interrupt({                                    # <- the run pauses here
        "visit_id": state["visit_id"],
        "customer": state["visit"]["customer_name"],
        "reason": state["reason"],
        "urgent": state.get("urgent", False),
        "last_customer_words": state.get("last_text"),
        "options": OPTIONS,
    })
    # ---- runs only after a supervisor resumes the call ----
    action = (resolution or {}).get("action")
    if action not in OPTIONS:                                   # guardrail: allow-list, never trust input
        action = "callback"
    note = security.redact(security.sanitize_input((resolution or {}).get("note", ""), 200))
    if action == "confirm_original":
        pg.set_visit_status(state["visit_id"], "confirmed")
    elif action == "cancel_and_backfill":
        pg.cancel_and_backfill(state["visit_id"])
    mongo.resolve_decision(state["call_id"], {"action": action, "note": note})
    text = f"{action}: {note}".strip(": ")
    harness.notify(state["call_id"], "resolved", text, action=action)
    return {"human_resolution": text, "transcript": [{"speaker": "human", "text": text}]}


def finalize_node(state: dict) -> dict:
    mongo.save_transcript(state["call_id"], state["visit_id"], state["lang"], state["transcript"],
                          state.get("human_resolution") or state.get("reason"))
    if not state.get("requires_human"):
        mongo.log_decision(state["call_id"], state["visit_id"], state["visit"]["customer_id"],
                           state["decision"], state["reason"], requires_human=False,
                           details=state.get("details"), rag=state.get("rag_result"))
        _decision_event(state)
    harness.notify(state["call_id"], "done", None)
    return {}
