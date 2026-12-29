import json

from resolveai.monitor import compare, snapshot


def test_volume_and_alerts():
    baseline = [("billing", 100)] * 100
    assert compare(baseline, baseline[:-1])["status"] == "insufficient_volume"
    assert compare(baseline, baseline)["status"] == "stable"
    assert compare(baseline, [("billing", 130)] * 100)["status"] == "investigate"
    assert (
        compare(baseline, [("refund", 100)] * 20 + baseline[:80])["status"]
        == "investigate"
    )


def test_no_user_input_in_events(client, capsys):
    marker = "private-probe"

    @client.app.get("/synthetic-failure")
    def fail():
        raise RuntimeError(marker)

    responses = [
        client.get("/" + marker),
        client.get("/synthetic-failure"),
        client.post("/api/v1/sessions", json={"password": marker}),
    ]
    assert [r.status_code for r in responses] == [404, 500, 422]
    out = capsys.readouterr()
    assert marker not in out.out + out.err
    for line, response in zip(out.out.splitlines(), responses, strict=True):
        item = json.loads(line)
        assert item["request_id"] == response.headers["X-Request-ID"]
        assert item["status"] == response.status_code
        assert item["duration_ms"] >= 0


def test_snapshot(client):
    with client.app.state.engine.connect() as conn:
        report = snapshot(conn)
    assert report["expired"] >= 0
    assert report["drift"]["status"] == "insufficient_volume"
