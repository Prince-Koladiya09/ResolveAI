from evaluation.packet import packet, reviewed
from resolveai.demo_policies import POLICIES


def test_unsigned_packet():
    rows = packet()
    assert len({r["question"] for r in rows}) == 80
    assert sum(r["expected"] == "answer" for r in rows) == 60
    assert not reviewed(rows)
    for row in rows:
        evidence = row["evidence"]
        if evidence:
            start, end = evidence["span"]
            assert POLICIES[row["category"]][1][start:end] == evidence["passage"]
        else:
            assert row["expected"] == "abstain"
    signed = [{**row, "reviewer": "fixture"} for row in rows]
    assert reviewed(signed)
    assert not reviewed(signed[:-1])
    assert not reviewed(signed + [signed[-1]])
