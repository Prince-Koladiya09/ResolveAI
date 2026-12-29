"""Run the real adapter against disposable demo tickets and revisions."""

import json
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import text

from apps.api.main import create_app
from apps.worker.main import process
from resolveai.config import Settings
from resolveai.db import connect
from resolveai.knowledge import index, publish, stage
from resolveai.leases import claim


def run():
    settings = Settings()
    root = connect(settings)
    assert settings.profile == "demo" and root.url.host == "db" and settings.model_id
    name = "test_" + uuid4().hex
    with root.connect().execution_options(isolation_level="AUTOCOMMIT") as maintenance:
        maintenance.exec_driver_sql(f"CREATE DATABASE {name}")
        try:
            url = root.url.set(database=name).render_as_string(hide_password=False)
            test = settings.model_copy(
                update={"database_url": SecretStr(url), "dense_enabled": False}
            )
            engine = connect(test)
            config = Config("alembic.ini")
            config.attributes["engine"] = engine
            command.upgrade(config, "head")
            from argon2 import PasswordHasher

            from resolveai.demo_policies import POLICIES

            with engine.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO users(email,role,password_hash) VALUES('agent@resolveai.test','agent',:password)"
                    ),
                    {
                        "password": PasswordHasher().hash(
                            test.demo_agent_password.get_secret_value()
                        )
                    },
                )
                for slug, (title, body) in POLICIES.items():
                    publish(conn, index(conn, stage(conn, slug, title, body)))
            with TestClient(create_app(test)) as api:
                execute(api, engine, test)
            engine.dispose()
        finally:
            maintenance.exec_driver_sql(f"DROP DATABASE {name} WITH (FORCE)")
    root.dispose()


def execute(api, engine, test):
    base = "/api/v1"
    login = (
        api.post(
            base + "/sessions",
            json={
                "email": "agent@resolveai.test",
                "password": test.demo_agent_password.get_secret_value(),
            },
        )
        .raise_for_status()
        .json()
    )
    api.headers["X-CSRF-Token"] = login["csrf_token"]

    def post(url, **kwargs):
        return api.post(url, json=kwargs, headers={"Idempotency-Key": str(uuid4())})

    def create(query):
        ticket = (
            post(base + "/tickets", subject="Synthetic check", message=query)
            .raise_for_status()
            .json()["ticket"]
        )
        process(engine, claim(engine), test)
        url = base + "/tickets/" + ticket["id"]
        api.patch(
            url, json={"expected_version": 1, "action": "claim"}
        ).raise_for_status()
        return url

    def draft(url, settings):
        post(url + "/jobs", kind="draft", input_revision=1).raise_for_status()
        job = claim(engine)
        assert process(engine, job, settings)
        with engine.connect() as conn:
            row = (
                conn.execute(text("SELECT * FROM drafts WHERE job_id=:id"), job)
                .mappings()
                .one()
            )
            print(
                json.dumps(
                    {
                        "mode": row.mode,
                        "state": row.state,
                        "reason": row.abstention_reason,
                        "generation": row.retrieval_config_json["generation"],
                    }
                ),
                flush=True,
            )
        return api.get(base + "/drafts/" + str(row.id)).raise_for_status().json()

    billing = "My card was charged twice. Both charges are posted."
    url = create(billing)
    first = draft(url, test)
    assert first["mode"] == "generated" and first["sources"]
    post(
        url + "/reviews",
        decision="edit_approve",
        draft_id=first["id"],
        expected_version=2,
        final_text="Can you verify that the amounts on the two posted entries match?",
    ).raise_for_status()
    assert api.get(url).json()["ticket"]["status"] == "resolved"
    url = create("Does this have a lifetime guarantee?")
    assert draft(url, test)["state"] == "abstained"
    api.patch(
        url,
        json={
            "expected_version": 2,
            "action": "escalate",
            "reason": "No applicable policy",
        },
    ).raise_for_status()
    url = create("Can I return unused purchases within 30 days of delivery?")
    old = draft(url, test)
    assert old["mode"] == "generated"
    with engine.begin() as conn:
        rid = stage(
            conn,
            "returns",
            "Returns and refunds",
            "# Return eligibility\nUnused purchases can be returned within 45 days of delivery.",
        )
        publish(conn, index(conn, rid))
    assert (
        post(
            url + "/reviews", decision="approve", draft_id=old["id"], expected_version=2
        ).status_code
        == 409
    )
    new = draft(url, test)
    assert new["mode"] == "generated" and new["sources"][0]["revision"] == 2
    failed = test.model_copy(
        update={
            "generation_timeout": 0.001,
            "dense_enabled": True,
            "qdrant_url": "http://localhost:1",
        }
    )
    url = create(billing)
    item = draft(url, failed)
    assert item["mode"] == "extractive_fallback"
    post(
        url + "/reviews",
        decision="manual_approve",
        expected_version=2,
        reason="Timeout",
        final_text="Can you confirm both amounts?",
    ).raise_for_status()
    print("A1-A4 verified on disposable PostgreSQL")


if __name__ == "__main__":
    run()
