"""Run inside the local worker with a disposable Qdrant collection."""

import json
import math
from hashlib import sha256
from statistics import mean
from time import perf_counter
from uuid import uuid4

from resolveai.config import Settings
from resolveai.db import connect
from resolveai.dense import Vectors, active
from resolveai.fusion import fuse, rerank
from resolveai.lexical import search
from resolveai.networks import PINS

CASES = [
    ("I see two payments for one purchase", "billing", "Two posted charges"),
    ("What is a pending authorization?", "billing", "pending authorization"),
    ("A second card debit has appeared", "billing", "billing review"),
    ("Can I return an unused item after twenty days?", "returns", "within 30 days"),
    ("Who inspects a refund request?", "returns", "inspection"),
    ("How long do I have to send back an unopened purchase?", "returns", "30 days"),
    ("My shipment is overdue", "shipping", "late parcel"),
    ("Where do I check the latest parcel scan?", "shipping", "tracking scan"),
    ("The carrier lost the package", "shipping", "missing shipment"),
    ("Someone else logged into my profile", "access", "unauthorized login"),
    ("Can an agent ask me for my password?", "access", "Never ask"),
    ("How do I handle account takeover?", "access", "security"),
    ("The checkout button failed", "checkout", "checkout fails"),
    ("Should I retry after a payment error?", "checkout", "retry"),
    ("What browser details are needed for checkout?", "checkout", "browser version"),
    ("When does the service desk close?", "hours", "17:00"),
    ("Are you staffed on Friday?", "hours", "Friday"),
    ("What are your weekday support hours?", "hours", "09:00"),
    ("Can I pay with cryptocurrency?", None, None),
    ("How can I insure a package?", None, None),
    ("Is there a loyalty programme?", None, None),
    ("Do products include a lifetime warranty?", None, None),
    ("Can you gift wrap my purchase?", None, None),
    ("Will you match a competitor price?", None, None),
]


def benchmark():
    settings = Settings()
    engine = connect(settings)
    vectors = Vectors(settings.qdrant_url, settings.artifact_dir, "test_" + uuid4().hex)
    metrics = {k: [] for k in ["lexical", "dense", "hybrid", "reranked"]}
    examples = []
    with engine.connect() as conn:
        conn = conn.execution_options(isolation_level="REPEATABLE READ")
        rows = active(conn)
        corpus = sha256(
            json.dumps(
                sorted((r["slug"], r["number"], r["text"]) for r in rows.values())
            ).encode()
        ).hexdigest()
        try:
            vectors.sync(rows)
            vectors.indexed = None
            vectors.sync(rows)
            points = (
                vectors.client.get(vectors.path)
                .raise_for_status()
                .json()["result"]["points_count"]
            )
            assert points == len(rows)
            reduced = dict(rows)
            retired = next(iter(reduced))
            del reduced[retired]
            assert all(hit["id"] != retired for hit in vectors.query("policy", reduced))
            vectors.sync(rows)
            for query, slug, span in CASES:
                gold = {
                    k
                    for k, row in rows.items()
                    if row["slug"] == slug and span in row["text"]
                }
                if slug and not gold:
                    raise ValueError("Missing gold passage for " + slug)
                start = perf_counter()
                lexical = search(conn, query)
                mid = perf_counter()
                dense = vectors.query(query, rows)
                end = perf_counter()
                combined = fuse(lexical, dense)
                fused = perf_counter()
                ranked = rerank(query, combined, vectors.ranker)
                done = perf_counter()
                for name, hits, seconds in [
                    ("lexical", lexical, mid - start),
                    ("dense", dense, end - mid),
                    ("hybrid", combined, fused - start),
                    ("reranked", ranked, done - start),
                ]:
                    ids = [r["id"] for r in hits]
                    rank = next(
                        (i for i, key in enumerate(ids[:10], 1) if key in gold), None
                    )
                    metrics[name].append(
                        {
                            "recall": len(gold.intersection(ids[:5])) / len(gold)
                            if gold
                            else None,
                            "rr": 1 / rank if rank else 0,
                            "ms": seconds * 1000,
                        }
                    )
                examples.append(
                    {
                        "expected": slug,
                        "top": ranked[0]["slug"],
                        "score": ranked[0]["score"],
                    }
                )
        finally:
            vectors.drop_test_collection()
    report = {
        "corpus": corpus,
        "points": points,
        "models": PINS,
        "queries": len(CASES),
        "variants": {},
    }
    for name, values in metrics.items():
        answerable = [v for v in values if v["recall"] is not None]
        report["variants"][name] = {
            "n": len(answerable),
            "recall_at_5": mean(v["recall"] for v in answerable),
            "mrr_at_10": mean(v["rr"] for v in answerable),
            "p95_ms": sorted(v["ms"] for v in values)[
                math.ceil(0.95 * len(values)) - 1
            ],
        }
    threshold = max(v["score"] for v in examples if not v["expected"]) + 0.001
    report["validation_threshold"] = threshold
    report["unsupported"] = sum(not v["expected"] for v in examples)
    report["accepted_correct"] = sum(
        v["score"] >= threshold and v["top"] == v["expected"] for v in examples
    )
    report["cases"] = examples
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    benchmark()
