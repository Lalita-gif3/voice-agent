"""Plain-code safety nets that run BEFORE (and instead of) the LLM for things that must never fail:
safety hazards, do-not-call requests and vague times. Rules first, AI second."""
import re

URGENT_WORDS = [
    "burning", "burnt", "smoke", "smoking", "spark", "gas leak", "gas smell", "electric shock",
    "got a shock", "on fire", "caught fire",
    "jalne", "jalne ki", "jal raha", "jalta", "dhuan", "dhuaan", "aag lag", "current lag", "chingari",
    "जलने", "जल रहा", "धुआं", "धुआँ", "चिंगारी", "आग लग", "करंट",
]
DND_PHRASES = [
    "do not call", "don't call", "dont call", "stop calling", "never call", "remove my number",
    "call mat", "mat karna", "mat karo", "phone mat", "फोन मत", "कॉल मत", "फिर कॉल मत",
]
HEDGE_WORDS = [
    "maybe", "sometime", "not sure", "not totally sure", "i guess", "or so", "whenever", "any time",
    "shayad", "kabhi bhi", "pata nahi", "koi bhi time", "शायद", "कभी भी", "पता नहीं",
]
YES_WORDS = ["yes", "yeah", "yep", "ok", "okay", "sure", "fine", "haan", "han", "theek", "thik", "chalega",
             "हाँ", "हां", "ठीक", "चलेगा"]
NO_WORDS = ["no", "nahi", "nope", "not", "नहीं"]


def _has(text: str, words: list[str]) -> bool:
    t = text.lower()
    return any(w in t for w in words)


def _has_word(text: str, words: list[str]) -> bool:
    t = text.lower()
    return any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", t) for w in words)


def is_urgent(text: str) -> bool:
    return _has(text, URGENT_WORDS)


def is_dnd(text: str) -> bool:
    return _has(text, DND_PHRASES)


def is_hedged(text: str) -> bool:
    return _has(text, HEDGE_WORDS)


def says_yes(text: str | None) -> bool:
    if not text:
        return False
    t = text.lower()
    if _has_word(t, NO_WORDS) and not re.search(r"\b(no problem|not a problem)\b", t):
        return False
    return _has_word(t, YES_WORDS)


def guess_language(text: str, fallback: str = "en") -> str:
    """Cheap language guess used only when the LLM is skipped (urgent / do-not-call)."""
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    romanised = ["hai", "nahi", "mat ", "karna", "kar ", "aap", "mera", "mujhe", "bhaiya", "ki ", "se ", "raha"]
    return "hinglish" if any(w in text.lower() for w in romanised) else (fallback if fallback != "hi" else "en")
