"""The LangGraph that connects the three agents.

 START -> check_dnd -> calling --+--> detail <--> rag      (Detail agent, with FAQ lookups)
                                 |      |
                                 |      +--> decide          (Decision agent)
                                 +--------> decide
 any node can end in:  log_escalation -> human_handoff (interrupt) -> finalize -> END
                       finalize -> END   (automatic outcomes)
"""
from contextlib import contextmanager

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import END, START, StateGraph

from app import harness
from app.agents.calling import calling_node, check_dnd_node
from app.agents.decision import decide_node
from app.agents.detail import detail_node
from app.agents.faq import rag_node
from app.agents.handoff import finalize_node, human_handoff_node, log_escalation_node
from app.config import POSTGRES_DSN
from app.state import CallState


def _finished(state: dict):
    """If a node already reached a final outcome, go to the human path or straight to finalize."""
    if state.get("decision"):
        return "log_escalation" if state.get("requires_human") else "finalize"
    return None


def route_after_dnd(state):
    return _finished(state) or "calling"


def route_after_calling(state):
    return _finished(state) or ("decide" if state.get("dtmf_input") == "2" else "detail")


def route_after_detail(state):
    return _finished(state) or {"ask": "detail", "rag": "rag", "decide": "decide"}[state["next_action"]]


def route_after_rag(state):
    return _finished(state) or "detail"


def route_after_decide(state):
    return _finished(state) or "finalize"


def _announce(name, fn):
    """Publish 'node X started' so the web UI can light up the graph step by step. No-op in the CLI."""
    def run(state):
        harness.notify(state.get("call_id"), "node", name)
        return fn(state)
    return run


def build_graph(checkpointer):
    g = StateGraph(CallState)
    g.add_node("check_dnd", _announce("check_dnd", check_dnd_node))
    g.add_node("calling", _announce("calling", calling_node))
    g.add_node("detail", _announce("detail", detail_node))
    g.add_node("rag", _announce("rag", rag_node))
    g.add_node("decide", _announce("decide", decide_node))
    g.add_node("log_escalation", _announce("log_escalation", log_escalation_node))
    g.add_node("human_handoff", _announce("human_handoff", human_handoff_node))
    g.add_node("finalize", _announce("finalize", finalize_node))

    g.add_edge(START, "check_dnd")
    g.add_conditional_edges("check_dnd", route_after_dnd, ["calling", "log_escalation", "finalize"])
    g.add_conditional_edges("calling", route_after_calling, ["detail", "decide", "log_escalation", "finalize"])
    g.add_conditional_edges("detail", route_after_detail, ["detail", "rag", "decide", "log_escalation", "finalize"])
    g.add_conditional_edges("rag", route_after_rag, ["detail", "log_escalation", "finalize"])
    g.add_conditional_edges("decide", route_after_decide, ["finalize", "log_escalation"])
    g.add_edge("log_escalation", "human_handoff")
    g.add_edge("human_handoff", "finalize")
    g.add_edge("finalize", END)
    return g.compile(checkpointer=checkpointer)


@contextmanager
def open_graph():
    """Compile the graph with a PostgreSQL checkpointer (state survives restarts)."""
    with PostgresSaver.from_conn_string(POSTGRES_DSN) as saver:
        saver.setup()          # creates the checkpoint tables if they do not exist yet
        yield build_graph(saver)
