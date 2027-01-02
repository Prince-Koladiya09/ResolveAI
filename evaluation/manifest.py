"""Export aggregate provenance for a named frozen release."""

import json
from hashlib import sha256
from pathlib import Path

from sqlalchemy import text

from resolveai.config import Settings
from resolveai.db import connect
from resolveai.ollama import PROMPT_VERSION

from .packet import packet, reviewed


def release(settings, name):
    with connect(settings).connect() as conn:
        row = (
            conn.execute(
                text("""
          SELECT r.name,r.checksum,r.dataset_hash,r.run_id::text,r.rollback_id::text,r.rationale,
                 m.commit_sha,m.model_name,e.id::text AS evaluation,e.metrics->>'macro_f1' AS test_macro_f1
          FROM releases r JOIN runs m ON m.id=r.run_id
          JOIN evaluations e ON e.run_id=r.run_id AND e.release=r.name AND e.split='test'
          WHERE r.name=:name AND r.dataset_hash=e.dataset_hash
        """),
                {"name": name},
            )
            .mappings()
            .one()
        )
    cases = packet()
    paths = [
        "reports/review-packet.json",
        "reports/retrieval-validation.json",
        "reports/latency.md",
        "reports/intent-test-" + row.run_id + ".json",
        "reports/distilbert-experiment.json",
        "reports/adapter.json",
    ]
    return {
        "intent": dict(row),
        "generator": {
            "model": settings.model_id,
            "digest": settings.model_digest,
            "prompt": PROMPT_VERSION,
        },
        "review": {
            "cases": len(cases),
            "signed": reviewed(cases),
            "human_grounding": None,
            "time_saved": None,
        },
        "evidence_sha256": {
            p: sha256(Path(p).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for p in paths
        },
    }


if __name__ == "__main__":
    Path("reports/release.json").write_text(
        json.dumps(release(Settings(), "local-v1"), indent=2) + "\n", encoding="utf8"
    )
