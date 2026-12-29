"""Derive customer-only support text from the upstream train partition."""

import csv
import re
from hashlib import sha256
from pathlib import Path

import duckdb
import httpx
import yaml

from resolveai.dataset import prepare
from resolveai.redact import redact


def customer(value, name):
    turns = [
        turn.removeprefix(name + ": ")
        for turn in value.split(" | ")
        if turn.startswith(name + ": ")
    ]
    return redact(re.sub(r"\bORD-\d+\b", "[order]", " ".join(turns)))


def main():
    config = yaml.safe_load(Path("configs/sentiment-source.yaml").read_text())
    source = Path("data/raw/sent-train.parquet")
    source.parent.mkdir(exist_ok=True, parents=True)
    if not source.exists():
        response = httpx.get(config["url"], timeout=90, follow_redirects=True)
        source.write_bytes(response.raise_for_status().content)
    if sha256(source.read_bytes()).hexdigest() != config["raw_sha256"]:
        raise ValueError("Unexpected source revision")
    rows = (
        duckdb.read_parquet(str(source))
        .project("chat_id,conversation,customer_name,sentiment")
        .fetchall()
    )
    count = 0
    with Path(config["input"]).open("w", encoding="utf8", newline="") as output:
        table = csv.writer(output, lineterminator="\n")
        table.writerow(["conversation", "text", "label"])
        for ident, value, name, label in sorted(rows):
            if label == "Mixed":
                count += 1
                continue
            table.writerow(
                [sha256(ident.encode()).hexdigest(), customer(value, name), label]
            )
    print("Mixed excluded", count)
    config["sha256"] = sha256(Path(config["input"]).read_bytes()).hexdigest()
    work = Path("artifacts/sentiment-data.yaml")
    work.parent.mkdir(exist_ok=True)
    work.write_text(yaml.safe_dump(config))
    prepare(work)


if __name__ == "__main__":
    main()
