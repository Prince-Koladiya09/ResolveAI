from types import SimpleNamespace
from typing import ClassVar
from uuid import uuid4

import pytest

from resolveai.evaluation import compare, evaluate


class Example:
    p: ClassVar = {"labels": ["account", "other"], "task": "intent"}

    def rank(self, value):
        return value, 1, True

    def predict(self, value):
        return "unknown", []


def test_missing_metric_is_null():
    rows = [{"text": v, "label": v, "split": "validation"} for v in Example.p["labels"]]
    metrics = compare(rows, Example(), "validation")
    assert metrics["macro_f1"] == 1
    assert metrics["error_when_accepted"] is None and metrics["coverage"] == 0
    with pytest.raises(ValueError, match="support"):
        compare(rows[:1], Example(), "validation")


def test_test_guard():
    with pytest.raises(ValueError, match="final"):
        evaluate(None, SimpleNamespace(split="test", final=False))


def test_freeze_and_single_use(database, tmp_path, monkeypatch):
    from hashlib import sha256

    from psycopg.types.json import Jsonb
    from sqlalchemy import text

    from resolveai.dataset import encode
    from resolveai.db import connect
    from resolveai.evaluation import freeze
    from resolveai.linear import LABELS

    monkeypatch.chdir(tmp_path)
    test = database.model_copy(update={"artifact_dir": tmp_path})
    labels = sorted(LABELS["sentiment"])
    model = {
        "task": "sentiment",
        "format": "tfidf-v1",
        "labels": labels,
        "features": labels,
        "idf": [1] * 3,
        "weights": [[1, 0, 0], [0, 1, 0], [0, 0, 1]],
        "bias": [0] * 3,
        "threshold": 0.2,
    }
    raw = encode(model)
    checksum = sha256(raw).hexdigest()
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / (checksum + ".json")).write_bytes(raw)
    rows = [
        {
            "id": split + label,
            "group": split + label,
            "text": label,
            "label": label,
            "split": split,
        }
        for split in ("train", "validation", "test")
        for label in labels
    ]
    records = b"".join(encode(r) + b"\n" for r in rows)
    digest = sha256(records).hexdigest()
    (tmp_path / "records.jsonl").write_bytes(records)
    (tmp_path / "manifest.json").write_bytes(
        encode({"dataset_hash": digest, "counts": {"train": labels}, "rows": rows})
    )
    engine = connect(test)
    with engine.begin() as conn:
        run = conn.scalar(
            text("""
           INSERT INTO runs(task,model_name,stage,commit_sha,config_json,dataset_hash,checksum)
           VALUES('sentiment','fixture','active','fixture',:config,:dataset,:checksum) RETURNING id
        """),
            {
                "config": Jsonb({"dataset": str(tmp_path)}),
                "dataset": digest,
                "checksum": checksum,
            },
        )
    args = SimpleNamespace(
        run_id=run,
        release="fixture",
        reason="Regression only",
        split="validation",
        final=False,
    )
    with pytest.raises(ValueError, match="validation"):
        freeze(test, args)
    evaluate(test, args)
    freeze(test, args)
    args.split = "test"
    args.final = True
    evaluate(test, args)
    with pytest.raises(ValueError, match="already evaluated"):
        evaluate(test, args)
    with engine.begin() as conn:
        conn.execute(text("UPDATE runs SET stage='archived' WHERE id=:id"), {"id": run})
    engine.dispose()


def test_run_access(client, account):
    url = "/api/v1/runs"
    assert client.get(url).status_code == 401
    for role in ("agent", "admin"):
        client.post("/api/v1/sessions", json=account(role)).raise_for_status()
        resp = client.get(url + "?limit=1")
        if role == "agent":
            assert resp.status_code == 403
        else:
            body = resp.json()
            assert body["next_cursor"]
            first = body["items"][0]["id"]
            assert client.get(url + "/" + first).json()["id"] == first
            assert (
                client.get(url, params={"cursor": body["next_cursor"]}).json()["items"][
                    0
                ]["id"]
                != first
            )
            assert client.get(url + "/" + str(uuid4())).status_code == 404
            assert client.get(url + "?cursor=bad").status_code == 422
