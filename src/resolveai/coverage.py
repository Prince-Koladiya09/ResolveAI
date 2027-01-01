from collections import Counter
from pathlib import Path

from pydantic import ValidationError

from .outcomes import Outcome, outcome


def audit(lines):
    counts = Counter()
    unique = {}
    for line in lines:
        try:
            row = Outcome.model_validate_json(line)
        except ValidationError:
            counts["invalid"] += 1
            continue
        if row.key in unique:
            counts["duplicate_rows"] += 1
            unique[row.key] = "ambiguous_key"
        else:
            unique[row.key] = outcome(row)
    counts.update(unique.values())
    eligible = counts["positive"] + counts["negative"]
    status = (
        "requires_review" if counts["positive"] and counts["negative"] else "blocked"
    )
    return {
        "status": status,
        "horizon_hours": 24,
        "eligible": eligible,
        "counts": dict(counts),
        "training_authorized": False,
    }


def inventory(root):
    path = Path(root) / "outcomes.jsonl"
    if not path.exists():
        return {"source": "missing", **audit([])}
    with path.open("rb") as rows:
        return {"source": "local_manifest", **audit(rows)}
