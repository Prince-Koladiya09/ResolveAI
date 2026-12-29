from uuid import uuid4

import pytest
from sqlalchemy import text

from apps.worker.main import process
from resolveai.chunking import chunks
from resolveai.knowledge import index
from resolveai.leases import claim

base = "/api/v1"


def login(client, credentials):
    identity = client.post(base + "/sessions", json=credentials).json()
    client.headers["X-CSRF-Token"] = identity["csrf_token"]


def upload(client, raw, key):
    return client.post(
        base + "/documents",
        headers={"Idempotency-Key": key},
        data={"slug": "warranty", "title": "Warranty"},
        files={"file": ("policy.md", raw, "text/markdown")},
    )


def test_offsets():
    value = "# First\n" + "word " * 460 + "\n# Next\nLast sentence"
    a, b, c = chunks_list = list(chunks(value))
    assert a["heading"] == b["heading"] == "First"
    assert len(a["text"].split()) == 350 and len(b["text"].split()) == 160
    assert c["text"] == "Last sentence"
    for chunk in chunks_list:
        assert value[chunk["start_offset"] : chunk["end_offset"]] == chunk["text"]


@pytest.mark.parametrize(
    ("raw", "status"),
    [(b"\xff", 422), (b"a\0b", 422), (b"x" * 2097153, 413), (b"# Header", 422)],
)
def test_invalid(client, account, raw, status):
    login(client, account("admin"))
    assert upload(client, raw, "invalid").status_code == status


def test_publish_retire(client, account):
    login(client, account())
    assert upload(client, b"No access", "blocked").status_code == 403
    login(client, account("admin"))
    engine = client.app.state.engine

    def build(raw):
        key = uuid4().hex
        created = upload(client, raw, key)
        assert created.status_code == 201
        assert upload(client, raw, key).json() == created.json()
        rid = created.json()["revision_id"]
        job = claim(engine)
        while str(job.revision_id) != rid:
            process(engine, job)
            job = claim(engine)
        assert process(engine, job)
        with engine.begin() as conn:
            index(conn, job.revision_id)
        preview = client.get(base + "/revisions/" + rid).json()
        assert len(preview["chunks"]) == preview["index_manifest"]["count"] == 1
        return rid, preview["chunks"][0]["id"]

    def action(rid, verb):
        return client.post(
            base + "/revisions/" + rid + "/actions", json={"action": verb}
        )

    def search():
        return client.get(base + "/search?q=warranty").json()["items"]

    old, chunk = build(b"# Warranty\nWarranty lasts seven days.")
    assert action(old, "activate").status_code == 200
    new, replacement = build(b"# Warranty\nWarranty lasts ten days.")
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE revisions SET index_manifest='{}' WHERE id=:id"), {"id": new}
        )
    assert action(new, "activate").status_code == 409
    assert [hit["id"] for hit in search()] == [chunk]
    with engine.begin() as conn:
        index(conn, new)
    assert action(new, "activate").status_code == 200
    assert [hit["id"] for hit in search()] == [replacement]
    evidence = client.get(base + "/chunks/" + chunk).json()
    assert not evidence["active"] and "seven" in evidence["excerpt"]
    assert action(new, "retire").status_code == 200
    assert not search()
    assert len(client.get(base + "/documents").json()["items"][0]["revisions"]) == 2
