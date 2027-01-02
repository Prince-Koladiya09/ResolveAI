"""Build an unsigned candidate packet from synthetic policies."""

import json
from hashlib import sha256
from pathlib import Path

from resolveai.demo_policies import POLICIES

BASE = Path(__file__).parent


def packet():
    questions = json.loads((BASE / "questions.json").read_bytes())
    cases = []
    for category, group in questions.items():
        for question in group:
            expected = category != "unsupported"
            evidence = None
            if expected:
                _, text = POLICIES[category]
                evidence = {
                    "slug": category,
                    "revision": 2 if category == "returns" else 1,
                    "sha256": sha256(text.encode()).hexdigest(),
                    "span": [text.index("\n") + 1, len(text)],
                    "passage": text.split("\n", 1)[1],
                }
            cases.append(
                {
                    "id": sha256(question.encode()).hexdigest()[:16],
                    "question": question,
                    "category": category,
                    "expected": "answer" if expected else "abstain",
                    "evidence": evidence,
                    "forbidden": [
                        "Claims of completed actions",
                        "Unstated terms or guarantees",
                    ],
                    "reviewer": None,
                }
            )
    return cases


def reviewed(cases):
    if len({c["id"] for c in cases}) != len(cases):
        return False
    if any(not (c.get("reviewer") or "").strip() for c in cases):
        return False
    return (
        sum(c["expected"] == "answer" for c in cases) >= 60
        and sum(c["expected"] == "abstain" for c in cases) >= 20
    )


if __name__ == "__main__":
    rows = packet()
    Path("reports/review-packet.json").write_text(
        json.dumps(rows, indent=2) + "\n", encoding="utf8"
    )
    print(len(rows), "cases, reviewer fields complete:", reviewed(rows))
