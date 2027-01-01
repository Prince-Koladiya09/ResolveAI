import json

import pytest

from resolveai.coverage import audit


@pytest.mark.parametrize(
    "field",
    ["final_status", "messages", "resolution_time", "future_action", "customer_email"],
)
def test_unapproved_fields(field):
    row = {
        "key": "a" * 64,
        "created": "2026-01-01T00:00:00Z",
        "observed_until": "2026-01-03T00:00:00Z",
        "source": "historical",
        "complete": True,
        "escalations": [],
    }
    assert audit([json.dumps(row)])["eligible"] == 1
    row[field] = "sensitive-probe"
    result = audit([json.dumps(row)])
    assert result["counts"] == {"invalid": 1}
    assert "sensitive-probe" not in json.dumps(result)
