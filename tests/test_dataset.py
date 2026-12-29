import json
from copy import deepcopy
from pathlib import Path

import pytest

from resolveai.dataset import read_rows
from resolveai.grouping import group, split, validate


def test_duplicates():
    rows = [
        {"id": str(i), "text": value, "label": "other"}
        for i, value in enumerate(
            [
                "Please send order 123",
                "send order 987",
                "Unrelated issue",
                "Issue continued",
                "The customer requests that the broken item be returned for an immediate refund",
                "The customer requests that the broken item be returned for an immediate refund!",
                "Password reset",
                "Unable to reset my login",
            ]
        )
    ]
    rows[2]["conversation"] = rows[3]["conversation"] = "abc"
    rows[6]["template"] = rows[7]["template"] = "login"
    group(rows)
    assert len({row["group"] for row in rows}) == 4
    for i in range(0, 8, 2):
        assert rows[i]["group"] == rows[i + 1]["group"]


def test_reproducible_and_isolated():
    rows = [
        {"id": str(i), "group": str(i // 2), "label": str(i % 2)} for i in range(60)
    ]
    copy = deepcopy(rows)
    split(rows, 42)
    split(copy, 42)
    assert rows == copy
    rows[0]["split"] = "test" if rows[1]["split"] != "test" else "train"
    with pytest.raises(ValueError, match="leakage"):
        validate(rows, {"0", "1"})
    with pytest.raises(ValueError, match="Missing"):
        validate(copy, {"0", "1", "missing"})


def test_invalid_labels_and_private_text():
    records = [
        {"message": "Please do not email me@example.com", "intent": "bill"},
        {"message": "raw missing value"},
        {"message": "raw invalid", "intent": "unmapped"},
    ]
    rows, bad = read_rows(
        records,
        {
            "revision": "v1",
            "mapping": {"billing": ["bill"]},
            "text": "message",
            "label": "intent",
        },
    )
    assert len(bad) == 2 and "raw" not in str(bad)
    assert rows[0]["text"] == "Please do not email [email]"


def test_demo_boundaries():
    cases = json.loads(Path("data/fixtures/tickets.json").read_bytes())
    assert len({r["id"] for r in cases}) >= 30
    assert sum(r["unsupported"] for r in cases) >= 5
