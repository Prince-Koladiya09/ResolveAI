import json
from hashlib import sha256

import pytest

from resolveai.inference import route
from resolveai.linear import LABELS, LinearModel


def artifact():
    return {
        "format": "tfidf-v1",
        "task": "intent",
        "labels": sorted(LABELS["intent"]),
        "features": ["parcel", "delivery", "parcel delivery"],
        "idf": [1, 1, 1],
        "weights": [[0, 0, 0], [0, 0, 0], [1, 1, 3], [0, 0, 0], [0, 0, 0], [0, 0, 0]],
        "bias": [0] * 6,
        "threshold": 1.5,
    }


def restore(value):
    raw = json.dumps(value).encode()
    return LinearModel(raw, sha256(raw).hexdigest(), "intent")


def test_reload_and_review():
    for _ in range(2):
        model = restore(artifact())
        assert model.predict("Parcel delivery")[0] == "delivery"
        assert model.predict("parcel")[0] == "unknown"
        assert model.predict("aardvark")[0] == "unknown"
        label, reasons = route(model, "my card was charged twice")
        assert label == "billing" and "Rule" in reasons[0]
        assert route(model, "charged twice, please refund")[0] == "unknown"


def test_invalid_model():
    with pytest.raises(ValueError, match="digest"):
        LinearModel(b"untrusted", "invalid", "intent")
    with pytest.raises(ValueError, match="label"):
        restore({**artifact(), "labels": sorted(LABELS["intent"], reverse=True)})
    with pytest.raises(ValueError, match="shape"):
        restore({**artifact(), "idf": []})
