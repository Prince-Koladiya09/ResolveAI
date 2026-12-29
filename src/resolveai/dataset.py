import csv
import json
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import median

import yaml

from .grouping import group, split, validate
from .redact import redact

VERSION = "redact-1/groups-1"


def encode(value):
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode()


def read_rows(source, config):
    mapping = {
        name: label for label, names in config["mapping"].items() for name in names
    }
    if len(mapping) != sum(map(len, config["mapping"].values())):
        raise ValueError("Ambiguous mapping")
    rows = []
    invalid = []
    for i, record in enumerate(source, 1):
        key = sha256(encode([config["revision"], i])).hexdigest()[:24]
        label = record.get(config["label"])
        raw = record.get(config["text"])
        if (
            label not in mapping
            or not raw
            or not raw.strip()
            or None in record
            or "\x00" in raw
        ):
            invalid.append(
                {
                    "id": key,
                    "reason": "missing_label" if not label else "invalid_record",
                }
            )
            continue
        clean = redact(re.sub(r"\{\{[^}]*\}\}", "[slot]", raw))
        if not clean:
            invalid.append({"id": key, "reason": "empty"})
            continue
        row = {"id": key, "text": clean, "label": mapping[label]}
        for name in ("conversation", "template"):
            if record.get(name):
                row[name] = sha256(record[name].encode()).hexdigest()
        rows.append(row)
    return rows, invalid


def prepare(path):
    config = yaml.safe_load(Path(path).read_text(encoding="utf8"))
    raw = Path(config["input"])
    checksum = sha256(raw.read_bytes()).hexdigest()
    if checksum != config["sha256"]:
        raise ValueError("Source checksum mismatch")
    destination = Path(config["output"])
    destination.mkdir(exist_ok=True, parents=True)
    with raw.open(encoding="utf-8-sig", newline="") as f:
        rows, invalid = read_rows(csv.DictReader(f, strict=True), config)
    (destination / "quarantine.json").write_bytes(encode(invalid))
    if invalid:
        raise ValueError(f"Rejected {len(invalid)} records. Inspect quarantine IDs.")
    group(rows)
    totals = split(rows, config["seed"])
    validate(rows, set(config["mapping"]))
    for row in rows:
        row["checksum"] = sha256(row["text"].encode()).hexdigest()
    body = b"".join(encode(r) + b"\n" for r in rows)
    groups = Counter(r["group"] for r in rows)
    lengths = [len(r["text"].split()) for r in rows]
    summary = {
        "version": VERSION,
        "source": config["source"],
        "revision": config["revision"],
        "seed": config["seed"],
        "source_hash": checksum,
        "dataset_hash": sha256(body).hexdigest(),
        "mapping_hash": sha256(encode(config["mapping"])).hexdigest(),
        "counts": totals,
        "records": len(rows),
        "groups": len(groups),
        "duplicate_groups": sum(n > 1 for n in groups.values()),
        "missing_labels": 0,
        "words": {"min": min(lengths), "median": median(lengths), "max": max(lengths)},
    }
    manifest = {
        **summary,
        "rows": [{k: r[k] for k in ["id", "group", "checksum", "split"]} for r in rows],
    }
    (destination / "records.jsonl").write_bytes(body)
    (destination / "manifest.json").write_bytes(encode(manifest))
    (destination / "summary.json").write_text(
        json.dumps(summary, sort_keys=True, indent=2) + "\n", encoding="utf8"
    )
    print(json.dumps(summary, indent=2))
    return summary


def load(path):
    folder = Path(path)
    manifest = json.loads((folder / "manifest.json").read_bytes())
    body = (folder / "records.jsonl").read_bytes()
    if sha256(body).hexdigest() != manifest["dataset_hash"]:
        raise ValueError("Dataset hash mismatch")
    rows = [json.loads(line) for line in body.splitlines()]
    validate(rows, set(manifest["counts"]["train"]))
    if len(manifest["rows"]) != len(rows) or any(
        any(row[k] != v for k, v in entry.items())
        for row, entry in zip(rows, manifest["rows"], strict=True)
    ):
        raise ValueError("Manifest mismatch")
    return rows, manifest
