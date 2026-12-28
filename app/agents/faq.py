"""FAQ node: answer a customer question from the FAQ and price list (RAG), or admit we don't know."""
from app import harness
from app.agents.common import Talk, escalate
from app.rag.retriever import answer_question


def rag_node(state: dict) -> dict:
    question, lang = state["customer_text"], state["lang"]
    t = Talk(lang, state["call_id"])
    result = answer_question(question, lang)
    harness.notify(state["call_id"], "rag", score=round(result.score, 2), abstained=result.abstained,
                   topic=result.source_topic)
    out = {"rag_result": result.model_dump(), "customer_text": None}

    if result.abstained:
        # Not in our FAQ / price list: never guess, say so and pass to a human.
        reason = (f"RAG abstained (best match '{result.source_topic}', score {result.score:.2f}): "
                  f"no FAQ or price-list entry answers '{question}'; passed to a human.")
        return {**out, **escalate(t, state, reason, visit_status="awaiting_quote", say="unknown")}

    t.agent_text(result.answer)
    return {**out, "transcript": t.lines, "next_action": "ask", "prompt_key": "after_faq"}
