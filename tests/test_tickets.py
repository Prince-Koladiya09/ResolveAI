from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from sqlalchemy import text

from apps.worker.main import process
from resolveai.leases import claim, finish, heartbeat

path = "/api/v1/tickets"


@pytest.fixture
def agent(client, account):
    login = client.post("/api/v1/sessions", json=account()).json()
    client.headers["X-CSRF-Token"] = login["csrf_token"]
    with client.app.state.engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE jobs SET state='superseded',lease_token=null,lease_until=null WHERE state IN ('queued','running')"
            )
        )
    return client


def create(agent, subject="Duplicate charge", key=None):
    return agent.post(
        path,
        json={
            "subject": subject,
            "message": "Do not call 212-555-1212 or email me@example.org about 4111 1111 1111 1111",
        },
        headers={"Idempotency-Key": key or uuid4().hex},
    )


def test_concurrent_replay(agent):
    with ThreadPoolExecutor(2) as pool:
        a, b = pool.map(lambda _: create(agent, key="repeat"), range(2))
    assert a.status_code == b.status_code == 201
    assert a.json() == b.json()
    assert create(agent, "different", "repeat").status_code == 409
    url = path + "/" + a.json()["ticket"]["id"]
    detail = agent.get(url).json()
    assert len(detail["jobs"]) == 1
    assert (
        detail["messages"][0]["body_redacted"]
        == "Do not call [phone] or email [email] about [payment]"
    )
    with ThreadPoolExecutor(2) as pool:
        results = list(
            pool.map(
                lambda _: (
                    agent.patch(
                        url, json={"action": "claim", "expected_version": 1}
                    ).status_code
                ),
                range(2),
            )
        )
    assert sorted(results) == [200, 409]
    assert (
        agent.patch(
            url,
            json={"action": "escalate", "expected_version": 2, "reason": "supervisor"},
        ).json()["status"]
        == "escalated"
    )
    assert (
        agent.patch(url, json={"action": "resume", "expected_version": 3}).json()[
            "status"
        ]
        == "in_review"
    )


def test_paging(agent):
    for _ in range(3):
        create(agent, "testing cursor")
    params = {"q": "testing cursor", "limit": 2}
    first = agent.get(path, params=params).json()
    create(agent, "testing cursor")
    second = agent.get(path, params={**params, "cursor": first["next_cursor"]}).json()
    assert len(first["items"]) == 2 and len(second["items"]) == 1
    assert len({i["id"] for i in first["items"] + second["items"]}) == 3
    assert agent.get(path + "?cursor=invalid").status_code == 422


def test_lease_recovery(agent):
    target = create(agent).json()["ticket"]["id"]
    engine = agent.app.state.engine
    job = claim(engine)
    assert heartbeat(engine, job)
    assert claim(engine) is None
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE jobs SET lease_until=now()-interval '1 minute' WHERE id=:id"),
            job,
        )
    new = claim(engine)
    assert new.id == job.id and new.lease_token != job.lease_token
    assert new.lease_expiries == 1
    assert not heartbeat(engine, job)
    assert not finish(engine, job, lambda conn: pytest.fail("stale write"))
    assert process(engine, new)
    result = agent.get(path + "/" + target).json()
    assert result["predictions"][0]["label"] == "unavailable"
    assert result["escalation_probability"] is None
    assert {p["task"] for p in result["predictions"]} == {
        "intent",
        "priority",
        "sentiment",
    }
    assert all(p["confidence"] is None for p in result["predictions"])
    assert result["jobs"][0]["state"] == "succeeded"


def test_new_message(agent):
    url = path + "/" + create(agent).json()["ticket"]["id"]
    engine = agent.app.state.engine
    job = claim(engine)
    body = {"expected_version": 1, "message": "I called twice"}
    headers = {"Idempotency-Key": "retry"}
    response = agent.post(url + "/messages", json=body, headers=headers)
    assert response.status_code == 201
    assert (
        agent.post(url + "/messages", json=body, headers=headers).json()
        == response.json()
    )
    assert not finish(engine, job, lambda conn: pytest.fail("stale result"))
    assert agent.get("/api/v1/jobs/" + str(job.id)).json()["state"] == "superseded"
    assert agent.get(url).json()["ticket"]["message_revision"] == 2
    assert claim(engine).input_revision == 2
