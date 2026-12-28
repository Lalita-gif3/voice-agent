"""Pydantic models shared by the agents.

DetailPayload is the JSON the Detail agent must produce. Its field names are the SAME
keys used in data/finetune_samples.jsonl, so a fine-tuned model could drop in with no adapter.
"""
from typing import Literal, Optional

from pydantic import BaseModel, Field

Language = Literal["en", "hi", "hinglish"]

# What the customer wants to do, read from their words.
Intent = Literal[
    "confirm",          # keep the visit
    "reschedule",       # wants a different time
    "cancel",           # will not be home / does not want the visit
    "price_inquiry",    # asks about cost -> goes to RAG
    "question",         # any other question about the service (timings, payment...) -> RAG
    "off_topic",        # jokes, general knowledge, chit-chat: nothing to do with this visit
    "escalate_urgent",  # safety problem (burning smell, smoke, sparks, gas)
    "dnd_opt_out",      # "do not call me again"
    "unclear",          # cannot tell -> ask once, then a human
]

# The only four bookable windows (see time_slots table). Anything else must be null.
SlotCode = Literal["09:00-11:00", "11:00-13:00", "14:00-16:00", "16:00-18:00"]


class DetailPayload(BaseModel):
    """Structured details extracted from one free-text or spoken reply (Hindi/Hinglish/English)."""

    language: Language = Field(description="Language of the reply: en, hi (Hindi), or hinglish (mixed).")
    intent: Intent = Field(description="What the customer wants.")
    appliance_problem: Optional[str] = Field(
        default=None, description="Short English description of the fault, or null if not mentioned.")
    address_landmark: Optional[str] = Field(
        default=None, description="Landmark near the address, or null if not mentioned.")
    preferred_slot: Optional[SlotCode] = Field(
        default=None,
        description="Preferred slot mapped to one of the four slot codes. Null if not given or if too vague.")
    urgency_flag: bool = Field(
        default=False, description="True for safety risks: burning smell, smoke, sparks, gas, electric shock.")
    ambiguity_flag: bool = Field(
        default=False, description="True if the time or request is vague, e.g. 'sometime after lunch, maybe'.")


class RAGResult(BaseModel):
    """Outcome of looking a question up in the FAQ and price list."""

    question: str
    answer: Optional[str] = None       # None when abstained
    source_topic: Optional[str] = None
    score: float = 0.0                 # cosine similarity of the best chunk
    abstained: bool = False            # True -> say "I don't know" and hand to a human
