import pytest

from resolveai.fusion import fuse, rerank
from resolveai.networks import windows


def test_rank_math():
    a, b = {"id": 1}, {"id": 2}
    hits = fuse([a, b], [b])
    assert [hit["id"] for hit in hits] == [2, 1]
    assert hits[0]["score"] == pytest.approx(1 / 62 + 1 / 61)
    assert hits[1]["score"] == pytest.approx(1 / 61)


def test_tail_preserved():
    parts = list(windows(list(range(900)), 254))
    assert parts[0][-32:] == parts[1][:32]
    assert parts[-1][-1] == 899
    assert max(map(len, parts)) <= 254


def test_rerank_boundary():
    class Ranker:
        def score(self, query, value):
            return int(value.strip())

    items = [{"heading": "", "text": str(i), "score": 1} for i in range(20)]
    result = rerank("q", items, Ranker())
    assert len(result) == 10 and result[0]["text"] == "9"
