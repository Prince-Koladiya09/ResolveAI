"""Explicit validation and frozen release evaluation."""

import json
import math
import re
from pathlib import Path
from time import perf_counter

from psycopg.types.json import Jsonb
from sqlalchemy import text

from .dataset import load
from .db import connect
from .inference import model, route
from .redact import redact


def compare(rows, artifact, split):
    labels = artifact.p["labels"]
    matrix = [[0] * len(labels) for _ in labels]
    errors = []
    timings = []
    accepted = correct = 0
    for row in rows:
        if row["split"] != split:
            continue
        start = perf_counter()
        decision, _ = route(artifact, row["text"])
        timings.append((perf_counter() - start) * 1000)
        winner = artifact.rank(row["text"])[0]
        truth = row["label"]
        matrix[labels.index(truth)][labels.index(winner)] += 1
        if decision != "unknown":
            accepted += 1
            correct += int(decision == truth)
        if winner != truth and len(errors) < 10:
            errors.append(
                {
                    "id": row["id"],
                    "expected": truth,
                    "predicted": winner,
                    "routed": decision,
                }
            )
    if not timings:
        raise ValueError("No labeled rows")
    by_label = {}
    for i, label in enumerate(labels):
        support = sum(matrix[i])
        predicted = sum(r[i] for r in matrix)
        if not support:
            raise ValueError("No support for required class")
        by_label[label] = {
            "support": support,
            "recall": matrix[i][i] / support,
            "f1": 2 * matrix[i][i] / (support + predicted),
        }
    return {
        "n": len(timings),
        "labels": labels,
        "confusion": matrix,
        "by_label": by_label,
        "macro_f1": sum(v["f1"] for v in by_label.values()) / len(labels),
        "coverage": accepted / len(timings),
        "error_when_accepted": 1 - correct / accepted if accepted else None,
        "p95_ms": sorted(timings)[math.ceil(0.95 * len(timings)) - 1],
        "errors": errors,
    }


def evaluate(settings, args):
    if (args.split == "test") != args.final or (args.final and not args.release):
        raise ValueError("Test requires --final and a frozen --release")
    engine = connect(settings)
    with engine.begin() as conn:
        run = (
            conn.execute(
                text("SELECT * FROM runs WHERE id=:id FOR UPDATE"), {"id": args.run_id}
            )
            .mappings()
            .one()
        )
        if run.task not in ("intent", "sentiment") or not run.checksum:
            raise ValueError("Select a registered classifier")
        release = None
        if args.final:
            release = args.release
            frozen = conn.scalar(
                text("""
                SELECT id FROM releases WHERE run_id=:id AND name=:name AND checksum=:checksum AND dataset_hash=:dataset_hash
            """),
                {**run, "name": release},
            )
            if not frozen or conn.scalar(
                text("SELECT id FROM evaluations WHERE release=:name"),
                {"name": release},
            ):
                raise ValueError("Release is not frozen or was already evaluated")
        rows, manifest = load(run.config_json["dataset"])
        if manifest["dataset_hash"] != run.dataset_hash:
            raise ValueError("Wrong corpus")
        artifact = model(settings.artifact_dir, run.checksum, run.task)
        metrics = compare(rows, artifact, args.split)
        evaluation = conn.scalar(
            text("""
            INSERT INTO evaluations(run_id,dataset_hash,split,release,metrics)
            VALUES(:id,:dataset_hash,:split,:release,:metrics) RETURNING id
        """),
            {**run, "split": args.split, "release": release, "metrics": Jsonb(metrics)},
        )
    engine.dispose()
    report = {
        "evaluation": str(evaluation),
        "run": str(run.id),
        "task": run.task,
        "model": run.model_name,
        "split": args.split,
        "commit": run.commit_sha,
        "checksum": run.checksum,
        "dataset": run.dataset_hash,
        **metrics,
    }
    path = Path("reports") / f"{run.task}-{args.split}-{run.id}"
    path.parent.mkdir(exist_ok=True)
    path.with_suffix(".json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )
    lines = [
        f"# {run.task.title()} {args.split}",
        "",
        f"Run {run.id} at commit {run.commit_sha}",
        "",
        f"Corpus {run.dataset_hash}",
        "",
        f"Artifact {run.checksum}",
        "",
        (
            f"Macro F1 {metrics['macro_f1']:.4f} on {metrics['n']} rows before abstention. "
            f"Routed coverage {metrics['coverage']:.2%}. Single-process prediction p95 {metrics['p95_ms']:.3f} ms."
        ),
        "",
        "| Class | Support | Recall | F1 |",
        "|---|---:|---:|---:|",
    ]
    lines.extend(
        f"| {label} | {row['support']} | {row['recall']:.3f} | {row['f1']:.3f} |"
        for label, row in metrics["by_label"].items()
    )
    path.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf8")
    print(path, metrics["macro_f1"])


def freeze(settings, args):
    if not re.fullmatch(r"[a-z0-9-]{1,60}", args.release) or not redact(args.reason):
        raise ValueError("Supply a release slug and rationale")
    engine = connect(settings)
    with engine.begin() as conn:
        run = (
            conn.execute(
                text("SELECT * FROM runs WHERE id=:id AND stage='active' FOR UPDATE"),
                {"id": args.run_id},
            )
            .mappings()
            .one()
        )
        model(settings.artifact_dir, run.checksum, run.task)
        if not conn.scalar(
            text("SELECT id FROM evaluations WHERE run_id=:id AND split='validation'"),
            run,
        ):
            raise ValueError("Verify validation first")
        conn.execute(
            text("""
            INSERT INTO releases(name,run_id,checksum,dataset_hash,rationale,rollback_id)
            VALUES(:name,:id,:checksum,:dataset_hash,:reason,
                (SELECT id FROM runs WHERE task=:task AND stage='archived' ORDER BY created_at DESC LIMIT 1))
        """),
            {**run, "name": args.release, "reason": redact(args.reason)},
        )
    engine.dispose()
