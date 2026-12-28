"""MongoDB access: transcripts, extracted JSON, agent decision logs and security events.

These documents have changing shapes (different fields per call), grow with every turn and are
read as whole records, so a document store fits better than fixed SQL columns.

Guardrail: every document passes through security.redact_deep() before it is stored, so even if a
customer reads out a key or an error message echoes one, it never lands in the database.
"""
from datetime import datetime, timezone
from typing import Optional

from pymongo import ASCENDING, DESCENDING, MongoClient

from app.config import MONGO_DB, MONGO_URI
from app.security import redact_deep

_client: Optional[MongoClient] = None
COLLECTIONS = ("call_transcripts", "extracted_json", "agent_decision_logs", "security_events")


def db():
    global _client
    if _client is None:
        _client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    d = _client[MONGO_DB]
    d.agent_decision_logs.create_index([("requires_human", ASCENDING), ("resolved", ASCENDING),
                                        ("created_at", DESCENDING)])
    d.call_transcripts.create_index("call_id", unique=True)
    d.extracted_json.create_index([("call_id", ASCENDING), ("created_at", ASCENDING)])
    d.security_events.create_index([("created_at", DESCENDING)])
    return d


def _now():
    return datetime.now(timezone.utc)


def reset() -> None:
    d = db()
    for name in COLLECTIONS:
        d[name].delete_many({})


def save_transcript(call_id: str, visit_id: int, language: str, transcript: list[dict], outcome: Optional[str]) -> None:
    db().call_transcripts.update_one(
        {"call_id": call_id},
        {"$set": redact_deep({"visit_id": visit_id, "language": language, "turns": transcript,
                              "outcome": outcome, "updated_at": _now()}),
         "$setOnInsert": {"created_at": _now()}},
        upsert=True)


def save_extracted(call_id: str, visit_id: int, customer_text: str, extracted: dict, merged: dict) -> None:
    db().extracted_json.insert_one(redact_deep({
        "call_id": call_id, "visit_id": visit_id, "customer_text": customer_text,
        "extracted": extracted, "merged_so_far": merged, "created_at": _now()}))


def log_decision(call_id: str, visit_id: int, customer_id: int, decision: str, reason: str,
                 requires_human: bool, urgent: bool = False, details: Optional[dict] = None,
                 rag: Optional[dict] = None) -> None:
    db().agent_decision_logs.insert_one(redact_deep({
        "call_id": call_id, "visit_id": visit_id, "customer_id": customer_id,
        "decision": decision, "reason": reason, "requires_human": requires_human,
        "urgent": urgent, "resolved": not requires_human, "details": details or {},
        "rag": rag or {}, "created_at": _now()}))


def log_security_event(call_id: str, visit_id: int, kind: str, customer_text: str, matched: str) -> None:
    """A guardrail fired (secret probe, injection, abuse, off-topic). Text is redacted and capped."""
    db().security_events.insert_one(redact_deep({
        "call_id": call_id, "visit_id": visit_id, "kind": kind,
        "customer_text": (customer_text or "")[:200], "matched": matched, "created_at": _now()}))


def resolve_decision(call_id: str, resolution: dict) -> None:
    db().agent_decision_logs.update_one(
        {"call_id": call_id, "requires_human": True},
        {"$set": redact_deep({"resolved": True, "human_resolution": resolution, "resolved_at": _now()})})


def find_human_cases(only_open: bool = False) -> list[dict]:
    """The demo query: every case the agent sent to a human."""
    q = {"requires_human": True}
    if only_open:
        q["resolved"] = False
    return list(db().agent_decision_logs.find(q, {"_id": 0}).sort("created_at", DESCENDING))


def find_security_events(limit: int = 20) -> list[dict]:
    return list(db().security_events.find({}, {"_id": 0}).sort("created_at", DESCENDING).limit(limit))
