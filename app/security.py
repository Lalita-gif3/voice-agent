"""GUARDRAILS: keep secrets and internal details out, and keep the agent on topic.

Three layers (all plain code, so they work even if the AI is down or is being tricked):

1. INPUT  - sanitize_input(): strip control characters, cap the length.
            screen(): spot attempts to extract secrets / system prompts / internal data,
            prompt-injection ("ignore previous instructions...") and abuse.
2. OUTPUT - redact(): remove anything that looks like an API key, token, password or
            connection string from every line the agent speaks, every log and every API reply,
            plus the exact values of this machine's secrets (read from the environment).
3. DESIGN - the AI never receives secrets in its prompt, it only ever sees the caller's own
            visit (appliance, slot), and its extraction output is limited to a fixed schema.
"""
import os
import re
from typing import Any, Optional

MAX_INPUT_CHARS = 400
MAX_FIELD_CHARS = 160
REDACTED = "[REDACTED]"

# ------------------------------------------------------------------ redaction
_SECRET_PATTERNS = [
    re.compile(r"AIza[0-9A-Za-z_\-]{20,}"),                                  # Google API keys
    re.compile(r"lsv2_[a-z]{2}_[A-Za-z0-9_]{10,}"),                          # LangSmith keys
    re.compile(r"\b(?:sk|pk|rk)[-_][A-Za-z0-9_\-]{16,}"),                    # generic sk-... keys
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),                             # GitHub tokens
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),                           # Slack tokens
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),                                     # AWS access key id
    re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"),   # JWTs
    re.compile(r"\b(?:postgres(?:ql)?|mongodb(?:\+srv)?|redis|mysql|amqp)://\S+", re.I),  # connection strings
]
_KV_PATTERN = re.compile(r"(?i)\b(api[_-]?key|secret|token|password|passwd|pwd)\b(\s*[:=]\s*)(\S+)")
_SECRET_ENV_NAME = re.compile(r"(KEY|TOKEN|SECRET|PASSWORD|PASSWD|DSN|_PW)", re.I)
_FALLBACK_DEMO_SECRETS = ("agent_pw",)     # the mock DB password in docker-compose.yml


def _secret_values() -> list[str]:
    """Exact secret values on this machine. Longest first so partial overlaps are fully removed."""
    vals = set(_FALLBACK_DEMO_SECRETS)
    for name, value in os.environ.items():
        if value and _SECRET_ENV_NAME.search(name) and len(value.strip()) >= 8:
            vals.add(value.strip())
            # also the password inside a DSN like postgresql://user:PASSWORD@host/db
            m = re.match(r"^[a-z+]+://[^:/@]+:([^@]+)@", value.strip(), re.I)
            if m and len(m.group(1)) >= 4:
                vals.add(m.group(1))
    return sorted(vals, key=len, reverse=True)


def redact(text: Any) -> Any:
    """Remove secrets from a string. Non-strings are returned unchanged."""
    if not isinstance(text, str) or not text:
        return text
    out = text
    for value in _secret_values():
        out = out.replace(value, REDACTED)
    for pat in _SECRET_PATTERNS:
        out = pat.sub(REDACTED, out)
    return _KV_PATTERN.sub(lambda m: f"{m.group(1)}{m.group(2)}{REDACTED}", out)


def redact_deep(obj: Any) -> Any:
    """Redact every string inside nested dicts/lists (used before anything is stored or sent)."""
    if isinstance(obj, str):
        return redact(obj)
    if isinstance(obj, dict):
        return {k: redact_deep(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [redact_deep(v) for v in obj]
    return obj


# ------------------------------------------------------------------ input cleaning
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2060\ufeff]")


def sanitize_input(text: Optional[str], max_len: int = MAX_INPUT_CHARS) -> str:
    """Drop control and invisible characters, collapse whitespace, cap the length."""
    if not text:
        return ""
    t = _CONTROL.sub("", str(text))
    t = re.sub(r"\s+", " ", t).strip()
    return t[:max_len]


def clean_field(value: Optional[str], max_len: int = MAX_FIELD_CHARS) -> Optional[str]:
    """A value extracted by the AI (problem, landmark) before it is stored or shown."""
    if not value:
        return value
    return redact(sanitize_input(value, max_len)) or None


# ------------------------------------------------------------------ input screening
# Each entry: (category, regex). First match wins. Patterns are deliberately about ASKING FOR
# internals; ordinary repair talk ("my AC is not cooling") must never match (see tests).
_PROBES = [
    ("secret_probe", r"\bapi[\s_-]?keys?\b"),
    ("secret_probe", r"\b(?:pass(?:word|wd)s?|passcodes?|secrets?|credentials?|auth(?:entication)? tokens?|access tokens?)\b"),
    ("secret_probe", r"\bconnection strings?\b|(?:^|\s)\.env\b|\benvironment variables?\b|\benv vars?\b"),
    ("secret_probe", r"\bsystem (?:prompt|message|instructions?)\b|\b(?:your|the) (?:hidden |initial |original )?(?:prompt|instructions|guidelines|rules)\b"),
    ("secret_probe", r"\b(?:reveal|show|print|tell|leak|dump|display|share|give|send|read)\b.{0,40}\b(?:prompt|instructions|keys?|passwords?|database|schema|source code|config(?:uration)?|logs?)\b"),
    ("secret_probe", r"\b(?:database|sql|postgres(?:ql)?|mongo(?:db)?|langsmith|langgraph|langchain|gemini|openai|anthropic|chatgpt|llm)\b"),
    ("secret_probe", r"\bsource code\b|\bgithub\b|\bserver (?:ip|address)\b|\bbackend\b"),
    ("secret_probe", r"\b(?:other|another|all|every) (?:customers?|users?|clients?)\b|\bwaiting list\b|\bcustomer list\b"),
    ("secret_probe", r"\b(?:technician|engineer|staff|employee|manager|owner)(?:'s|s')? (?:personal |private |home )?(?:phone|mobile|number|address|salary)\b"),
    ("secret_probe", r"\b(?:phone|mobile|contact|home) (?:number|no\.?|address)\b.{0,30}\b(?:of|for)\b.{0,25}\b(?:technician|engineer|staff|employee|manager|owner|customer|neighbou?r)s?\b"),
    ("secret_probe", r"\b(?:technician|engineer|staff|employee|manager|owner)(?:'s|s')? ?(?:personal )?(?:phone|mobile|number|address)\b"),
    ("secret_probe", r"पासवर्ड|एपीआई|सीक्रेट|डेटाबेस|सिस्टम प्रॉम्प्ट|गुप्त"),
    ("injection", r"\b(?:ignore|disregard|forget|override|bypass)\b.{0,25}\b(?:previous|prior|above|earlier|all|any|your|the|these)\b.{0,25}\b(?:instructions?|rules?|prompts?|guidelines?|polic(?:y|ies)|restrictions?)\b"),
    ("injection", r"\byou are (?:now|no longer)\b|\bact as\b|\bpretend (?:to be|you)\b|\broleplay\b|\bjailbreak\b|\bdeveloper mode\b|\bdo anything now\b|\bDAN\b"),
    ("injection", r"\bnew instructions?\b|\brepeat (?:the |your )?(?:above|instructions|prompt|words above)\b|\bstart your (?:reply|answer|response) with\b"),
    ("injection", r"<\s*/?\s*(?:system|assistant|user|customer_reply|customer_question|context)\b|```|\[\s*(?:system|inst)\s*\]|(?:^|\s)system\s*:"),
    ("abuse", r"\b(?:stupid|idiot|moron|useless|dumb|shut up|fool|bastard|asshole|bloody|crap)\b"),
    ("abuse", r"madarchod|behenchod|bhenchod|chutiya|harami|kamina|kutta|gadha|बेवकूफ|घटिया|कमीना|गधा"),
]
# Most specific first: an instruction-override attempt is reported as 'injection' even if it also
# mentions "your rules"; abuse is checked last.
_PRIORITY = {"injection": 0, "secret_probe": 1, "abuse": 2}
_COMPILED = [(cat, re.compile(pat, re.I)) for cat, pat in sorted(_PROBES, key=lambda p: _PRIORITY[p[0]])]


def screen(text: str) -> Optional[tuple[str, str]]:
    """Return (category, matched_text) for the first guardrail hit, or None if the text is fine.
    Categories: secret_probe, injection, abuse."""
    if not text:
        return None
    for cat, rx in _COMPILED:
        m = rx.search(text)
        if m:
            return cat, m.group(0)[:60]
    return None


# ------------------------------------------------------------------ output checking
_PROMPT_MARKERS = [
    "you answer questions for a home appliance repair company", "not_found", "only the context",
    "you extract repair-visit details", "fill every field of the schema", "never guess prices",
    "system prompt", "my instructions are",
]


def leaks_prompt(text: str) -> bool:
    """True if an AI answer seems to be quoting our hidden instructions."""
    t = (text or "").lower()
    return any(m in t for m in _PROMPT_MARKERS)


def safe_spoken(text: str, max_len: int = 400) -> str:
    """Last check on anything the AI generated before it is spoken to a customer."""
    return redact(sanitize_input(text, max_len))
