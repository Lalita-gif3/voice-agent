"""End-to-end tests of the 8 required cases against the real graph and databases.
Cases needing Gemini are skipped if GOOGLE_API_KEY is not set.

    docker compose run --rm app pytest -q tests/test_cases.py
"""
import os

import pytest

from app.db import mongo, pg
from app.graph import open_graph
from simulate import CASES, run_case

NEEDS_LLM = {"3", "4", "5", "7"}
BY_ID = {c["id"]: c for c in CASES}


@pytest.fixture(scope="module")
def graph():
    with open_graph() as g:
        yield g


def run(graph, cid):
    if cid in NEEDS_LLM and not os.getenv("GOOGLE_API_KEY"):
        pytest.skip("needs GOOGLE_API_KEY")
    return run_case(graph, BY_ID[cid])


def status_of(visit_id):
    return pg.get_visit_context(visit_id)["status"]


def test_case1_invalid_key(graph):
    r = run(graph, "1")
    assert r["decision"] == "escalate_human" and "invalid key" in r["reason"].lower()
    assert any("invalid_key" in e for e in r["effects"])


def test_case2_no_answer(graph):
    r = run(graph, "2")
    assert r["decision"] == "retry_no_answer" and not r["requires_human"]
    assert sum(e.startswith("call_responses") and "status=no_answer" in e for e in r["effects"]) == 2
    assert status_of(5) == "no_answer"


def test_case3_press1_then_not_home(graph):
    r = run(graph, "3")
    assert r["decision"] == "cancel_and_backfill"
    assert any("Sanjay Kulkarni" in e for e in r["effects"])        # slot refilled from the waiting list
    assert status_of(1) == "cancelled"


def test_case4_vague_time_goes_to_human(graph):
    r = run(graph, "4")
    assert r["decision"] == "escalate_human" and r["paused_for_human"]
    assert "Ambiguous" in r["reason"]


def test_case5_full_slot_offers_alternative(graph):
    r = run(graph, "5")
    assert r["decision"] == "reschedule" and "was full" in r["reason"]
    assert status_of(8) == "rescheduled"


def test_case6_burning_smell_is_urgent(graph):
    r = run(graph, "6")
    assert r["decision"] == "escalate_human" and "URGENT SAFETY" in r["reason"]
    assert mongo.find_human_cases()[0]["urgent"] is True


def test_case7_unknown_price_abstains(graph):
    r = run(graph, "7")
    assert r["decision"] == "escalate_human" and r["rag"]["abstained"]
    assert status_of(8) == "awaiting_quote"


def test_case8_do_not_call(graph):
    r = run(graph, "8")
    assert r["decision"] == "suppress_dnd"
    assert pg.get_visit_context(6)["do_not_call"] is True
