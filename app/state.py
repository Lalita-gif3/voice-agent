"""The shared state that flows through the LangGraph. One run = one call = one thread_id.
Values are plain dicts/strings so they checkpoint cleanly into PostgreSQL."""
import operator
from typing import Annotated, Optional, TypedDict


class CallState(TypedDict, total=False):
    # who / which call
    call_id: str                       # also the LangGraph thread_id
    visit_id: int
    visit: dict                        # visit + customer + technician row from Postgres
    lang: str                          # en | hi | hinglish: the language we speak back

    # what happened on the call
    dtmf_input: Optional[str]          # "1", "2", "3" or None
    customer_text: Optional[str]       # words still to be analysed by the Detail agent
    last_text: Optional[str]           # last thing the customer said (kept for decision reasons)
    transcript: Annotated[list[dict], operator.add]   # each node appends its new lines

    # conversation bookkeeping
    prompt_key: Optional[str]          # follow-up question the Detail agent should ask next
    prompt_kw: dict
    turns: int
    clarify_count: int
    asked_missing: int
    security_strikes: int              # attempts to extract secrets / inject instructions
    abuse_strikes: int
    offtopic_strikes: int
    ambiguous_quote: Optional[str]
    next_action: str                   # routing hint: ask | rag | decide

    # agent outputs
    details: dict                      # merged DetailPayload fields
    rag_result: dict                   # RAGResult as dict

    # the outcome
    decision: Optional[str]            # confirm | cancel_and_backfill | reschedule | escalate_human | suppress_dnd | retry_no_answer
    reason: Optional[str]              # one-line reason, logged and shown to operators
    requires_human: bool
    urgent: bool
    human_resolution: Optional[str]    # filled in when a supervisor resumes the run
