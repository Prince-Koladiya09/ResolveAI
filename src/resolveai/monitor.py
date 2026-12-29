"""Aggregate-only monitoring. No automated changes to deployed models."""

import json
from collections import Counter
from statistics import mean

from sqlalchemy import text

from resolveai.config import Settings
from resolveai.db import connect


def compare(reference, current):
    if min(len(reference), len(current)) < 100:
        return {
            "status": "insufficient_volume",
            "sizes": [len(reference), len(current)],
        }
    a, b = (Counter(label for label, _ in window) for window in (reference, current))
    distance = sum(
        abs(a[k] * len(current) - b[k] * len(reference)) for k in a.keys() | b.keys()
    ) / (2 * len(reference) * len(current))
    baseline, latest = (
        mean(size for _, size in window) for window in (reference, current)
    )
    shift = abs(latest - baseline) / max(1, baseline)
    return {
        "status": "investigate" if distance >= 0.2 or shift >= 0.3 else "stable",
        "intent_total_variation": round(distance, 4),
        "relative_length_change": round(shift, 4),
        "mean_lengths": [baseline, latest],
    }


def snapshot(conn):
    counts = dict(
        conn.execute(
            text("""
    SELECT (SELECT count(*) FROM jobs WHERE state='queued') AS queue_depth,
      (SELECT count(*) FROM jobs WHERE state='failed') AS failed,
      (SELECT sum(lease_expiries) FROM jobs) AS expired,
      (SELECT count(*) FROM drafts) AS drafts,
      (SELECT count(*) FROM reviews) AS reviews,
      (SELECT count(*) FROM drafts WHERE mode='extractive_fallback') AS fallbacks,
      (SELECT count(*) FROM drafts WHERE abstention_reason IS NOT NULL) AS abstentions,
      (SELECT count(*) FROM reviews WHERE decision IN ('approve','edit_approve')) AS approved,
      (SELECT count(*) FROM reviews WHERE decision='edit_approve') AS edited,
      (SELECT count(*) FROM reviews WHERE decision='manual_approve') AS manual
    """)
        )
        .mappings()
        .one()
    )
    counts["expired"] = counts["expired"] or 0
    for key, total in [
        ("fallbacks", "drafts"),
        ("abstentions", "drafts"),
        ("approved", "assisted"),
        ("edited", "approved"),
    ]:
        denominator = (
            counts["reviews"] - counts["manual"]
            if total == "assisted"
            else counts[total]
        )
        counts[key + "_rate"] = counts[key] / denominator if denominator else None
    rows = conn.execute(
        text("""
        WITH latest AS (
            SELECT DISTINCT ON (p.ticket_id,p.input_revision) p.label,length(m.body_redacted) AS size,m.created_at,m.id
            FROM predictions p JOIN messages m ON m.ticket_id=p.ticket_id AND m.sequence=p.input_revision
            WHERE p.task='intent' AND m.author_kind='customer'
            ORDER BY p.ticket_id,p.input_revision,p.created_at DESC,p.id DESC
        ) SELECT label,size FROM latest ORDER BY created_at DESC,id DESC LIMIT 200
    """)
    ).all()
    counts["drift"] = compare(rows[100:], rows[:100])
    return counts


if __name__ == "__main__":
    with connect(Settings()).connect() as conn:
        print(json.dumps(snapshot(conn), indent=2))
