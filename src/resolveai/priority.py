import re

RULES = [
    (
        "critical",
        "Reported account takeover",
        r"\b(?:unauthori[sz]ed (?:login|access)|(?:account|profile) (?:has been |was |is )?(?:hacked|taken over|compromised)|someone (?:else )?(?:signed|logged) (?:in|into)|account takeover)\b",
    ),
    (
        "high",
        "Duplicate posted charges",
        r"\b(?:two|both|duplicate|twice|double)\b.{0,60}\bposted\b|\bposted\b.{0,60}\b(?:two|both|duplicate|twice|double)\b",
    ),
    (
        "high",
        "Repeated unresolved complaint",
        r"\b(?:still (?:unresolved|waiting|not fixed)|already (?:reported|called|contacted)|(?:called|reported|complained) (?:twice|again)|third (?:attempt|time))\b",
    ),
    (
        "medium",
        "Routine account, order or payment issue",
        r"\b(?:account|password|orders?|charged?|charges|checkout|return|refund|parcels?|shipment|package|delayed|missing|delivery|error|broken)\b",
    ),
]


def priority(value):
    for label, reason, pattern in RULES:
        if re.search(pattern, value, re.IGNORECASE):
            if reason == "Duplicate posted charges" and (
                not re.search(
                    r"charge|debit|payment|card|transaction|entries",
                    value,
                    re.IGNORECASE,
                )
                or re.search(
                    r"not (?:both )?posted|neither.{0,20}posted", value, re.IGNORECASE
                )
            ):
                continue
            return label, ["Rule · " + reason]
    return "low", ["Rule · general information or no elevated signal"]
