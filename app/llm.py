"""Gemini model access through LangChain, with retry for free-tier rate limits."""
import time
from functools import lru_cache

from langchain_google_genai import ChatGoogleGenerativeAI

from app import security
from app.config import GEMINI_MODEL


@lru_cache(maxsize=1)
def get_llm() -> ChatGoogleGenerativeAI:
    # temperature 0: we want repeatable extraction, not creativity
    return ChatGoogleGenerativeAI(model=GEMINI_MODEL, temperature=0, max_retries=1)


class LLMUnavailable(RuntimeError):
    """The model could not be reached or returned unusable output after retries."""


def with_retry(fn, tries: int = 3, base_delay: float = 6.0):
    """Free tiers answer 429 when busy. Wait and retry, then give up with a clear error."""
    last = None
    for i in range(tries):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001 - any API/validation failure is retried the same way
            last = e
            if i < tries - 1:
                time.sleep(base_delay * (i + 1))
    # Guardrail: API errors can echo URLs/keys, so redact before the message goes anywhere.
    raise LLMUnavailable(security.redact(f"{type(last).__name__}: {str(last)[:160]}")) from last


def text_of(message) -> str:
    """AIMessage.content can be a string or a list of parts; return plain text."""
    c = message.content
    if isinstance(c, str):
        return c
    return "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in c)
