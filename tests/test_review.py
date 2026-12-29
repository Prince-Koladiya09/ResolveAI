import multiprocessing
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from apps.worker.main import process
from resolveai.db import connect
from resolveai.knowledge import index, publish, stage
from resolveai.leases import claim, finish
from resolveai.proposal import persist, prepare

base = "/api/v1"
billing = "My card was charged twice and both charges are posted."


@pytest.fixture
def desk(client, account):
    engine = client.app.state.engine
    with engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE jobs SET state='superseded',lease_until=null,lease_token=null WHERE state IN ('queued','running')"
            )
        )
        if not conn.scalar(text("SELECT count(*) FROM documents WHERE slug='billing'")):
            publish(
                conn,
                index(
                    conn,
                    stage(
                        conn,
                        "billing",
                        "Billing",
                        "# Duplicate charges\nTwo posted charges require billing review.",
                    ),
                ),
            )

    def signin(role="agent"):
        identity = client.post(base + "/sessions", json=account(role)).json()
        client.headers["X-CSRF-Token"] = identity["csrf_token"]

    signin()

    def post(url, body, key=None):
        return client.post(
            url, json=body, headers={"Idempotency-Key": key or uuid4().hex}
        )

    def draft(url, outage=False):
        response = post(url + "/jobs", {"kind": "draft", "input_revision": 1})
        assert response.status_code == 202
        job = claim(engine)
        if outage:

            def dense(*args):
                raise ConnectionError()

            def generator(*args):
                raise TimeoutError()

            proposal = prepare(engine, job, dense, generator)
            assert finish(engine, job, lambda c: persist(c, job, proposal))
        else:
            assert process(engine, job)
        result = client.get(base + "/jobs/" + str(job.id)).json()
        return client.get(base + "/drafts/" + result["result_id"]).json()

    def create(message=billing, outage=False):
        url = (
            base
            + "/tickets/"
            + post(base + "/tickets", {"message": message, "subject": "Review"}).json()[
                "ticket"
            ]["id"]
        )
        assert process(engine, claim(engine))
        assert (
            client.patch(
                url, json={"expected_version": 1, "action": "claim"}
            ).status_code
            == 200
        )
        return url, draft(url, outage)

    return create, post, draft, signin


def child_worker(database, interrupt):
    assert database.profile == "test"
    engine = connect(database)
    job = claim(engine)
    assert job.kind == "draft"
    if interrupt:
        prepare(engine, job)
        raise SystemExit(23)
    assert process(engine, job)


def test_restart_after_generation(desk, client, database):
    create, post, _, _ = desk
    url, _ = create()
    job = post(url + "/jobs", {"kind": "draft", "input_revision": 1}).json()
    ctx = multiprocessing.get_context("spawn")
    engine = client.app.state.engine
    params = {"id": job["job_id"]}
    for interrupt in (True, False):
        worker = ctx.Process(target=child_worker, args=(database, interrupt))
        worker.start()
        worker.join(30)
        if worker.is_alive():
            worker.terminate()
            worker.join()
            pytest.fail("Worker timed out")
        assert worker.exitcode == (23 if interrupt else 0)
        if interrupt:
            with engine.begin() as conn:
                assert (
                    conn.execute(
                        text(
                            "UPDATE jobs SET lease_until=now()-interval '1 minute' WHERE id=:id AND state='running'"
                        ),
                        params,
                    ).rowcount
                    == 1
                )
    with engine.connect() as conn:
        assert (
            conn.scalar(text("SELECT count(*) FROM drafts WHERE job_id=:id"), params)
            == 1
        )
        assert (
            conn.scalar(
                text(
                    "SELECT lease_expiries FROM jobs WHERE id=:id AND state='succeeded'"
                ),
                params,
            )
            == 1
        )


def test_a1_edit_and_audit(desk, client):
    create, post, _, _ = desk
    url, item = create()
    source = item["sources"][0]
    assert (
        client.get(base + "/chunks/" + source["chunk_id"]).json()["excerpt"]
        == item["text"]
    )
    result = post(
        url + "/reviews",
        {
            "decision": "edit_approve",
            "expected_version": 2,
            "draft_id": item["id"],
            "final_text": "Are both entries posted?",
        },
    )
    assert result.status_code == 201
    assert client.get(url).json()["reviews"][0]["decision"] == "edit_approve"
    engine = client.app.state.engine
    with engine.connect() as conn:
        assert (
            conn.scalar(
                text(
                    "SELECT count(*) FROM audit_events WHERE action='resolved' AND entity_id=:id"
                ),
                {"id": url.split("/")[-1]},
            )
            == 1
        )
    with pytest.raises(DBAPIError), engine.begin() as conn:
        conn.execute(
            text("DELETE FROM reviews WHERE id=:id"), {"id": result.json()["review_id"]}
        )
    assert (
        post(
            url + "/messages", {"message": "One more question", "expected_version": 3}
        ).status_code
        == 201
    )
    assert client.get(url).json()["ticket"]["status"] == "open"


def test_a2_abstain(desk, client):
    create, post, _, _ = desk
    url, item = create("Is there a lifetime guarantee?")
    assert item["state"] == "abstained" and not item["text"]
    assert (
        post(
            url + "/reviews",
            {"decision": "approve", "expected_version": 2, "draft_id": item["id"]},
        ).status_code
        == 409
    )
    assert (
        client.patch(
            url,
            json={
                "action": "escalate",
                "expected_version": 2,
                "reason": "No applicable policy",
            },
        ).status_code
        == 200
    )


def test_a3_stale_policy(desk, client):
    create, post, draft, _ = desk
    engine = client.app.state.engine

    def replace(days):
        with engine.begin() as conn:
            publish(
                conn,
                index(
                    conn,
                    stage(
                        conn,
                        "returns",
                        "Returns",
                        f"# Returns\nUnused purchases may be returned within {days} days.",
                    ),
                ),
            )

    replace(14)
    url, item = create("When can unused purchases be returned?")
    replace(30)
    assert (
        post(
            url + "/reviews",
            {"decision": "approve", "expected_version": 2, "draft_id": item["id"]},
        ).status_code
        == 409
    )
    assert not client.get(base + "/chunks/" + item["sources"][0]["chunk_id"]).json()[
        "active"
    ]
    assert "30 days" in draft(url)["text"]


def test_a4_manual(desk, client):
    create, post, _, _ = desk
    url, item = create(outage=True)
    assert item["mode"] == "extractive_fallback" and item["sources"]
    body = {
        "decision": "manual_approve",
        "expected_version": 2,
        "final_text": "Can you confirm both entries?",
    }
    assert post(url + "/reviews", body).status_code == 422
    assert (
        post(url + "/reviews", {**body, "reason": "Model timeout"}).status_code == 201
    )
    assert client.get(url).json()["reviews"][0]["draft_id"] is None


def test_a5_race_and_replay(desk, client):
    create, post, _, signin = desk
    url, item = create()
    body = {"decision": "approve", "expected_version": 2, "draft_id": item["id"]}
    signin()
    assert post(url + "/reviews", body).status_code == 403
    signin("admin")
    with ThreadPoolExecutor(2) as pool:
        results = list(
            pool.map(lambda key: post(url + "/reviews", body, key), ["one", "two"])
        )
    assert sorted(r.status_code for r in results) == [201, 409]
    i = next(i for i, r in enumerate(results) if r.status_code == 201)
    assert post(url + "/reviews", body, ["one", "two"][i]).json() == results[i].json()
    assert len(client.get(url).json()["reviews"]) == 1


def test_reject_then_message(desk, client):
    create, post, draft, _ = desk
    url, item = create()
    body = {"decision": "reject", "expected_version": 2, "draft_id": item["id"]}
    assert post(url + "/reviews", body).status_code == 422
    assert (
        post(url + "/reviews", {**body, "reason": "Too technical"}).json()["status"]
        == "in_review"
    )
    updated = draft(url)
    assert (
        post(
            url + "/messages", {"message": "More information", "expected_version": 3}
        ).status_code
        == 201
    )
    assert client.get(base + "/drafts/" + updated["id"]).json()["state"] == "superseded"
