import json
from datetime import UTC, datetime, timedelta

import pytest

from resolveai.coverage import audit, inventory

START = datetime(2026, 1, 1, tzinfo=UTC)


def record(hours=24, actor="human", **changes):
    return json.dumps(
        {
            "key": "a" * 64,
            "source": "historical",
            "created": START.isoformat(),
            "observed_until": (START + timedelta(hours=48)).isoformat(),
            "complete": True,
            "escalations": [
                {"actor": actor, "at": (START + timedelta(hours=hours)).isoformat()}
            ],
            **changes,
        }
    )


@pytest.mark.parametrize(
    ("hours", "expected"),
    [
        (-1, "inconsistent_timeline"),
        (0, "positive"),
        (24, "positive"),
        (24.001, "negative"),
        (49, "inconsistent_timeline"),
    ],
)
def test_timing(hours, expected):
    assert audit([record(hours)])["counts"] == {expected: 1}


def test_incomplete():
    for item in [
        record(1, complete=False),
        record(1, observed_until=(START + timedelta(hours=23)).isoformat()),
    ]:
        assert audit([item])["counts"] == {"incomplete": 1}


def test_source():
    assert audit([record(source="synthetic")])["eligible"] == 0
    assert audit([record(actor="automation")])["counts"] == {"negative": 1}
    assert audit([record(), record(25)])["eligible"] == 0
    assert audit([record(), record(25, key="b" * 64)])["status"] == "requires_review"


def test_missing(tmp_path):
    assert inventory(tmp_path)["status"] == "blocked"
