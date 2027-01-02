"""Shared validation-only protocol for isolated training processes."""

import json
import math
from pathlib import Path
from time import perf_counter

import psutil

from resolveai.dataset import load

SEED = 42


def corpus(task):
    rows, manifest = load(
        "artifacts/sentiment" if task == "sentiment" else "artifacts/bitext"
    )
    labels = sorted(manifest["counts"]["train"])

    def subset(name):
        return [
            (r["text"], labels.index(r["label"])) for r in rows if r["split"] == name
        ]

    return (
        subset("train"),
        subset("validation"),
        {
            "labels": labels,
            "task": task,
            "dataset_hash": manifest["dataset_hash"],
            "seed": SEED,
        },
    )


def score(rows, predicted, labels):
    matrix = [[0] * len(labels) for _ in labels]
    for (_, truth), pred in zip(rows, predicted, strict=True):
        matrix[truth][int(pred)] += 1
    recall = {}
    f1 = []
    for i, label in enumerate(labels):
        recall[label] = matrix[i][i] / sum(matrix[i])
        f1.append(2 * matrix[i][i] / (sum(matrix[i]) + sum(row[i] for row in matrix)))
    return {
        "n": len(rows),
        "confusion": matrix,
        "recall": recall,
        "macro_f1": sum(f1) / len(labels),
    }


def report(folder, meta, rows, adapter, predicted):
    stats = score(rows, predicted, meta["labels"])
    times = []
    for (value, _), expected in zip(rows[:100], predicted[:100], strict=True):
        start = perf_counter()
        label = adapter.rank(value)[0]
        times.append((perf_counter() - start) * 1000)
        if label != meta["labels"][int(expected)]:
            raise ValueError("Reload disagreement")
    memory = psutil.Process().memory_info()
    stats.update(
        meta,
        reload_checks=len(times),
        p95_ms=sorted(times)[math.ceil(0.95 * len(times)) - 1],
        bytes=sum(p.stat().st_size for p in folder.rglob("*") if p.is_file()),
        peak_rss_bytes=getattr(memory, "peak_wset", None),
        rss_bytes=memory.rss,
    )
    out = Path("reports") / (folder.name + "-experiment.json")
    out.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf8")
    print(stats["macro_f1"])


class Adapter:
    def __init__(self, folder):
        self.p = json.loads((folder / "metadata.json").read_bytes())

    def rank(self, value):
        scores = self.scores(value)
        order = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)
        return (
            self.p["labels"][order[0]],
            float(scores[order[0]] - scores[order[1]]),
            bool(value.strip()),
        )

    def predict(self, value):
        label, _, known = self.rank(value)
        return label if known else "unknown", [
            "Experimental model. Human review required."
        ]
