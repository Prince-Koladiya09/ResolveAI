from uuid import UUID

import pytest

from resolveai.output import validate
from training.adapter import examples


def test_synthetic_supervision():
    assert examples.audit() == {"training": 8, "held": 4, "origin": "synthetic"}
    for row in examples.TRAIN + examples.HELD:
        _, target, sources = examples.example(row)
        reply, _ = validate(target, [{**s, "id": UUID(s["id"])} for s in sources])
        assert reply.answer == row[2]
        assert not examples.example(row, False)[2]


def test_overlap(monkeypatch):
    monkeypatch.setattr(examples, "HELD", examples.TRAIN[:1])
    with pytest.raises(ValueError):
        examples.audit()


def test_sensitive(monkeypatch):
    monkeypatch.setattr(examples, "TRAIN", [("contact test@example.com", None, None)])
    with pytest.raises(ValueError):
        examples.audit()
