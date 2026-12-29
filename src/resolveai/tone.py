import re


def heuristic(query):
    positive = re.search(
        r"\b(?:great|love|amazing|excellent|happy|pleased|wonderful|helpful|thank you)\b",
        query,
        re.IGNORECASE,
    )
    negative = re.search(
        r"\b(?:angry|unhappy|terrible|furious|frustrated|hate|awful|upset|disappointed|unacceptable|not happy|not helpful)\b",
        query,
        re.IGNORECASE,
    )
    if (
        negative
        and positive
        and not re.search(r"\bnot (?:happy|helpful)\b", query, re.IGNORECASE)
    ):
        return "unknown", ["Heuristic · mixed cues require review"]
    label = "negative" if negative else "positive" if positive else "neutral"
    return label, [
        "Heuristic · word cues only. No validated sentiment model is active."
    ]
