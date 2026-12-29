"""Shared redaction for incoming English support text."""

import re
import unicodedata

EMAIL = re.compile(r"[\w.+%-]+@[\w.-]+\.[\w-]+")
PAYMENT = re.compile(r"\b(?:pi|ch|pm|txn|tok|pay)_[a-z0-9_-]+", re.IGNORECASE)
NUMBER = re.compile(r"(?<!\d)(?:\+?\d[\s().-]*){6,}\d")
SECURITY = re.compile(r"\b(?:cvv|cvc|pin)\s*[:=-]?\s*\d{3,6}\b", re.IGNORECASE)


def redact(raw: str) -> str:
    value = unicodedata.normalize("NFKC", raw)
    value = "".join(
        c for c in value if c.isspace() or unicodedata.category(c) not in {"Cf", "Cc"}
    )
    value = EMAIL.sub("[email]", value)
    value = PAYMENT.sub("[payment]", value)
    value = SECURITY.sub("[private]", value)
    value = NUMBER.sub(
        lambda m: "[payment]" if sum(c.isdigit() for c in m[0]) >= 13 else "[phone]",
        value,
    )
    return " ".join(value.split())
