import math
import re
from collections import Counter
from functools import lru_cache

from sqlalchemy import text

STOP = {
    "i",
    "my",
    "a",
    "and",
    "or",
    "the",
    "in",
    "on",
    "to",
    "of",
    "an",
    "is",
    "are",
    "was",
    "were",
    "can",
    "do",
    "does",
    "you",
    "for",
    "it",
    "if",
    "that",
    "me",
    "this",
    "how",
    "what",
    "be",
    "have",
    "has",
    "had",
    "please",
    "from",
    "with",
    "about",
}


def terms(query):
    return [t for t in re.findall(r"[a-z0-9]+", query.lower()) if t not in STOP]


@lru_cache(maxsize=4)
def snapshot(corpus):
    counts = [Counter(terms(heading + " " + body)) for _, heading, body in corpus]
    lengths = [sum(c.values()) for c in counts]
    average = sum(lengths) / max(len(counts), 1) or 1
    frequency = Counter(term for count in counts for term in count)
    weights = {
        t: math.log(1 + (len(counts) - n + 0.5) / (n + 0.5))
        for t, n in frequency.items()
    }
    return counts, lengths, average, weights


def search(conn, query, limit=20):
    rows = (
        conn.execute(
            text("""
        SELECT c.id,c.text,c.heading,c.revision_id,d.title,d.slug,r.number FROM documents d
        JOIN revisions r ON d.active_revision_id=r.id JOIN chunks c ON c.revision_id=r.id
        WHERE r.state='active' AND r.effective_at<=now()
        ORDER BY c.id
    """)
        )
        .mappings()
        .all()
    )
    corpus = tuple((r.id, r.heading, r.text) for r in rows)
    counts, lengths, average, weights = snapshot(corpus)
    result = []
    tokens = set(terms(query))
    for row, count, length in zip(rows, counts, lengths, strict=True):
        k = 1.5 * (0.25 + 0.75 * length / average)
        score = sum(
            weights[t] * count[t] * 2.5 / (count[t] + k)
            for t in sorted(tokens)
            if count[t]
        )
        if score > 0:
            result.append({**row, "score": score})
    ranked = sorted(result, key=lambda item: -item["score"])[:limit]
    if not ranked:
        return []
    active = set(
        conn.scalars(
            text(
                "SELECT active_revision_id FROM documents WHERE active_revision_id IS NOT NULL"
            )
        )
    )
    return [item for item in ranked if item["revision_id"] in active]
