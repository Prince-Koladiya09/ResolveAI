"""Print only aggregate outcome readiness and excluded source sizes."""

import json

from sqlalchemy import text

from resolveai.config import Settings
from resolveai.coverage import inventory
from resolveai.dataset import load
from resolveai.db import connect


def report(settings):
    if settings.profile != "demo":
        raise ValueError("Inventory is for local demo only")
    root = settings.artifact_dir
    excluded = {}
    for name in ("bitext", "sentiment"):
        path = root / name
        if path.is_dir():
            _, summary = load(path)
            excluded[name] = summary["records"]
    with connect(settings).connect() as conn:
        excluded["demo_tickets"] = conn.scalar(text("SELECT count(*) FROM tickets"))
    return {
        "excluded_sources": excluded,
        **inventory(root),
        "probability": None,
        "priority": "rules",
    }


if __name__ == "__main__":
    print(json.dumps(report(Settings()), indent=2))
