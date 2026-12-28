"""Demo web server: a live phone-call simulator, agent 'brain' view, schedule board and supervisor queue.

    docker compose up -d web        ->  http://localhost:8000

How it works: each call runs the real LangGraph in a background thread. A WebCustomer blocks the
thread whenever the agent waits for the person (a keypress or a reply); the browser polls for new
events and sends the person's input back. Scripted test cases play automatically.

Security notes (see also app/security.py):
- Listens on localhost only (docker-compose binds 127.0.0.1) and rejects unknown Host headers.
- Serves ONLY app/web/static. It never serves the project folder, so .env is unreachable.
- Never returns configuration values or secrets; every reply is passed through redact_deep().
- Inputs are length-limited and validated; errors return a generic message, never a stack trace.
- Strict Content-Security-Policy: no inline scripts, no external resources.
"""
import os
import threading
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from langgraph.types import Command
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import harness, security
from app.agents.handoff import OPTIONS
from app.config import GEMINI_MODEL, RAG_MIN_SCORE
from app.db import mongo, pg
from app.graph import open_graph
from app.harness import ScriptedCustomer, WebCustomer
from simulate import CASES

STATIC = Path(__file__).parent / "static"
SESSIONS: dict[str, dict] = {}
_STATE: dict = {}
SCRIPT_PACE = 0.9          # seconds between lines when a test case plays by itself


@asynccontextmanager
async def lifespan(app: FastAPI):
    with open_graph() as graph:        # PostgreSQL-backed graph (paused calls survive restarts)
        _STATE["graph"] = graph
        yield


app = FastAPI(title="QuickFix voice agent demo", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "[::1]"])


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["Content-Security-Policy"] = ("default-src 'self'; style-src 'self'; script-src 'self'; "
                                               "img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'")
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.exception_handler(Exception)
async def hide_errors(request: Request, exc: Exception):
    print("server error:", security.redact(repr(exc)))            # details only in the server log, redacted
    return JSONResponse({"error": "Something went wrong."}, status_code=500)


def clean(payload):
    """Everything leaving the server goes through the output guardrail."""
    return security.redact_deep(jsonable_encoder(payload))


# ---------------------------------------------------------------- models
class StartBody(BaseModel):
    visit_id: int = Field(ge=1, le=100000)
    case_id: Optional[str] = Field(default=None, max_length=8)


class InputBody(BaseModel):
    value: Optional[str] = Field(default=None, max_length=1000)    # None = silence / no answer


class ResumeBody(BaseModel):
    action: str = Field(max_length=40)
    note: str = Field(default="", max_length=300)


# ---------------------------------------------------------------- running calls
def _graph():
    return _STATE["graph"]


def _settle(call_id: str) -> None:
    """After the graph stops: is it finished or paused for a human?"""
    s = SESSIONS[call_id]
    snap = _graph().get_state(s["config"])
    if snap.next:
        s["status"] = "paused"
        s["interrupt"] = snap.tasks[0].interrupts[0].value
    else:
        s["status"], s["interrupt"] = "done", None


def _run(call_id: str, payload) -> None:
    s = SESSIONS[call_id]
    s["status"] = "running"
    try:
        _graph().invoke(payload, s["config"])
        _settle(call_id)
    except harness.CallAbandoned:
        s["status"] = "abandoned"
    except Exception as e:                                         # noqa: BLE001
        print("call error:", security.redact(repr(e)))
        s["status"] = "error"
        harness.notify(call_id, "error", "Something went wrong during this call.")


def _busy() -> bool:
    return any(s["status"] in ("running", "starting") for s in SESSIONS.values())


def _abandon_manual_calls() -> None:
    """A person's call that is just waiting for input is dropped when a new call starts."""
    for s in SESSIONS.values():
        if s["status"] in ("running", "starting") and isinstance(s["customer"], WebCustomer):
            s["customer"].abandon()
    for _ in range(30):                       # give the old thread a moment to stop
        if not _busy():
            break
        time.sleep(0.1)


@app.post("/api/calls")
def start_call(body: StartBody):
    _abandon_manual_calls()
    if _busy():
        raise HTTPException(409, "A test case is still playing. Wait for it to finish.")
    try:
        pg.get_visit_context(body.visit_id)
    except ValueError:
        raise HTTPException(404, "Unknown visit.")
    case = next((c for c in CASES if c["id"] == body.case_id), None) if body.case_id else None
    if body.case_id and not case:
        raise HTTPException(404, "Unknown test case.")
    if case:
        pg.reseed()                                                # fresh mock data so the case behaves as documented
        customer = ScriptedCustomer(case.get("keys", []), case.get("replies", []))
    else:
        customer = WebCustomer()
    call_id = f"web-{uuid.uuid4().hex[:8]}"
    harness.register(call_id, customer)
    harness.enable_events(call_id, pace=SCRIPT_PACE if case else 0.0)
    SESSIONS[call_id] = {"visit_id": case["visit_id"] if case else body.visit_id, "customer": customer,
                         "status": "starting", "interrupt": None, "case": case,
                         "config": {"configurable": {"thread_id": call_id}, "recursion_limit": 40,
                                    "run_name": f"web-{body.case_id or 'live'}",
                                    "tags": ["voice-agent", "web-ui"], "metadata": {"source": "web-ui"}}}
    payload = {"call_id": call_id, "visit_id": SESSIONS[call_id]["visit_id"], "transcript": []}
    threading.Thread(target=_run, args=(call_id, payload), daemon=True).start()
    return clean({"call_id": call_id, "visit_id": SESSIONS[call_id]["visit_id"], "scripted": bool(case)})


def _session(call_id: str) -> dict:
    s = SESSIONS.get(call_id)
    if not s:
        raise HTTPException(404, "Unknown call.")
    return s


@app.get("/api/calls/{call_id}")
def poll_call(call_id: str, since: int = 0):
    s = _session(call_id)
    events = harness.events_since(call_id, max(since, 0))
    return clean({"events": events, "next": max(since, 0) + len(events), "status": s["status"],
                  "waiting": getattr(s["customer"], "waiting", None), "interrupt": s["interrupt"]})


@app.post("/api/calls/{call_id}/input")
def send_input(call_id: str, body: InputBody):
    s = _session(call_id)
    if not isinstance(s["customer"], WebCustomer):
        raise HTTPException(400, "This call is a scripted test case.")
    if s["customer"].waiting is None:
        raise HTTPException(409, "The agent is not waiting for input.")
    s["customer"].feed(body.value)
    return {"ok": True}


@app.post("/api/calls/{call_id}/resume")
def resume_call(call_id: str, body: ResumeBody):
    """Supervisor decision for a call the agent handed to a human (LangGraph Command(resume=...))."""
    s = _session(call_id)
    if s["status"] != "paused":
        raise HTTPException(409, "This call is not waiting for a human.")
    if body.action not in OPTIONS:
        raise HTTPException(422, "Unknown action.")
    threading.Thread(target=_run, args=(call_id, Command(resume={"action": body.action, "note": body.note})),
                     daemon=True).start()
    return {"ok": True}


# ---------------------------------------------------------------- dashboard data
@app.get("/api/board")
def board():
    with pg.connect() as c:
        techs = c.execute("SELECT id, name, skills FROM technicians WHERE active ORDER BY id").fetchall()
        slots = [r["code"] for r in c.execute("SELECT code FROM time_slots ORDER BY start_time").fetchall()]
        cells = c.execute(
            """SELECT fs.technician_id, to_char(lower(fs.slot_range),'HH24:MI') || '-' || to_char(upper(fs.slot_range),'HH24:MI') AS slot,
                      v.id AS visit_id, cu.name AS customer, v.appliance_type AS appliance, v.status, fs.source
               FROM final_schedule fs JOIN visits v ON v.id = fs.visit_id JOIN customers cu ON cu.id = v.customer_id
               WHERE fs.booking_status = 'confirmed' AND lower(fs.slot_range)::date = CURRENT_DATE + 1""").fetchall()
        visits = c.execute(
            """SELECT v.id, cu.name, v.appliance_type, v.issue_summary, v.time_slot, v.status, cu.language_pref AS lang,
                      cu.do_not_call, t.name AS technician
               FROM visits v JOIN customers cu ON cu.id = v.customer_id
               LEFT JOIN final_schedule fs ON fs.visit_id = v.id AND fs.booking_status = 'confirmed'
               LEFT JOIN technicians t ON t.id = fs.technician_id
               WHERE v.scheduled_date = CURRENT_DATE + 1 ORDER BY v.id""").fetchall()
        waiting = c.execute(
            """SELECT w.priority_rank AS rank, cu.name, w.appliance_type AS appliance, w.preferred_slot AS slot, w.status
               FROM waiting_list w JOIN customers cu ON cu.id = w.customer_id ORDER BY w.priority_rank""").fetchall()
        names = {r["id"]: r["name"] for r in c.execute(
            "SELECT v.id, cu.name FROM visits v JOIN customers cu ON cu.id = v.customer_id").fetchall()}
    cases = mongo.find_human_cases()
    human = [{"call_id": d["call_id"], "visit_id": d["visit_id"], "customer": names.get(d["visit_id"], "?"),
              "reason": d["reason"], "urgent": d.get("urgent", False), "resolved": d.get("resolved", False),
              "decision": d["decision"], "resolution": d.get("human_resolution"), "at": d["created_at"]}
             for d in cases[:12]]
    return clean({"technicians": techs, "slots": slots, "cells": cells, "visits": visits, "waiting": waiting,
                  "human": human, "security": mongo.find_security_events(8), "options": OPTIONS})


@app.get("/api/status")
def status():
    ok_pg = ok_mongo = False
    try:
        with pg.connect() as c:
            c.execute("SELECT 1")
        ok_pg = True
    except Exception:                                               # noqa: BLE001
        pass
    try:
        mongo.db().command("ping")
        ok_mongo = True
    except Exception:                                               # noqa: BLE001
        pass
    tracing = os.getenv("LANGSMITH_TRACING", "").lower() == "true" and bool(os.getenv("LANGSMITH_API_KEY"))
    return {"postgres": ok_pg, "mongo": ok_mongo, "model": GEMINI_MODEL, "tracing": tracing,
            "rag_threshold": RAG_MIN_SCORE, "busy": _busy()}


@app.get("/api/cases")
def cases():
    kind = lambda i: "guard" if i.startswith("G") else ("extra" if i in "ABCD" else "required")   # noqa: E731
    return [{"id": c["id"], "title": c["title"], "visit_id": c["visit_id"], "kind": kind(c["id"])} for c in CASES]


@app.post("/api/reset")
def reset():
    _abandon_manual_calls()
    if _busy():
        raise HTTPException(409, "A test case is still playing. Wait for it to finish.")
    pg.reseed()
    mongo.reset()
    SESSIONS.clear()
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")      # the ONLY folder that is served
