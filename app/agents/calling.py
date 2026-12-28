"""CALLING AGENT: plays the key menu and saves every response.

Handles: key 1/2/3 (with a suitable reply to each), a wrong key (re-prompt once), no answer
(one retry), and spoken words instead of a key (passed on to the Detail agent).
Every attempt is written to Postgres call_responses, including silence and wrong keys.
"""
import re

from app import harness, security
from app.agents.common import Talk, escalate
from app.db import pg

MAX_ATTEMPTS = 2   # first try + one retry / re-prompt


def check_dnd_node(state: dict) -> dict:
    """Gate before every call: never ring someone who opted out."""
    ctx = pg.get_visit_context(state["visit_id"])
    harness.notify(state["call_id"], "meta", customer=ctx["customer_name"], lang=ctx["language_pref"])
    base = {"visit": ctx, "lang": ctx["language_pref"], "turns": 0, "clarify_count": 0, "asked_missing": 0,
            "details": {}, "requires_human": False, "urgent": False, "transcript": []}
    if ctx["do_not_call"]:
        pg.log_call_response(state["visit_id"], state["call_id"], 1, None, "opted_out",
                             "Call not placed: customer is on the do-not-call list")
        pg.set_visit_status(state["visit_id"], "do_not_call")
        base.update(decision="suppress_dnd",
                    reason="Customer is on the do-not-call list, so no call was placed.")
    return base


def calling_node(state: dict) -> dict:
    cid, vid = state["call_id"], state["visit_id"]
    customer = harness.get(cid)
    t = Talk(state["lang"], cid)
    last_status, last_key = None, None

    for attempt in range(1, MAX_ATTEMPTS + 1):
        t.agent("menu")
        raw = customer.press()
        resp = security.sanitize_input(raw) or None     # guardrail: clean + cap length
        t.customer(resp)

        if resp is None:                                         # no answer
            pg.log_call_response(vid, cid, attempt, None, "no_answer", None)
            last_status = "no_answer"
            continue
        if resp in ("1", "2", "3"):                              # a valid key
            pg.log_call_response(vid, cid, attempt, resp, "answered", None)
            t.agent({"1": "key1", "2": "key2", "3": "key3"}[resp])
            return {"dtmf_input": resp, "transcript": t.lines,
                    "next_action": "decide" if resp == "2" else "detail"}
        if re.fullmatch(r"[0-9*#]+", resp):                      # a wrong key such as 7
            pg.log_call_response(vid, cid, attempt, resp, "invalid_key", None)
            t.agent("invalid")
            last_status, last_key = "invalid_key", resp
            continue
        # Words instead of a key: record them, let the Detail agent interpret.
        pg.log_call_response(vid, cid, attempt, None, "answered", security.redact(resp))
        return {"dtmf_input": None, "customer_text": resp, "transcript": t.lines, "next_action": "detail"}

    # Both attempts failed.
    if last_status == "no_answer":
        pg.set_visit_status(vid, "no_answer")
        return {"decision": "retry_no_answer", "requires_human": False, "transcript": t.lines,
                "reason": f"No answer after {MAX_ATTEMPTS} attempts; visit left unconfirmed and the slot "
                          f"kept, call to be retried later."}
    return escalate(t, state,
                    f"Repeated invalid key press ('{last_key}') after one re-prompt; no valid choice received.")
