import time
from pathlib import Path
from uuid import uuid4

import httpx
from sqlalchemy import text

from .db import connect


def smoke(settings):
    if settings.profile != "demo" or not settings.demo_agent_password:
        raise ValueError("Local demo required")
    host = (
        "http://127.0.0.1:8000"
        if Path("/.dockerenv").exists()
        else "http://127.0.0.1:8100"
    )
    with httpx.Client(base_url=host + "/api/v1/", trust_env=False, timeout=10) as api:

        def create(path, body):
            return (
                api.post(path, json=body, headers={"Idempotency-Key": str(uuid4())})
                .raise_for_status()
                .json()
            )

        user = create(
            "sessions",
            {
                "email": "agent@resolveai.test",
                "password": settings.demo_agent_password.get_secret_value(),
            },
        )
        api.headers["X-CSRF-Token"] = user["csrf_token"]
        try:
            ticket = create(
                "tickets",
                {
                    "subject": "Billing review",
                    "message": "My card was charged twice. Both charges are posted.",
                },
            )["ticket"]
            path = "tickets/" + ticket["id"]
            api.patch(
                path, json={"expected_version": 1, "action": "claim"}
            ).raise_for_status()
            job = create(path + "/jobs", {"kind": "draft", "input_revision": 1})
            for _ in range(330):
                result = api.get("jobs/" + job["job_id"]).raise_for_status().json()
                if result["state"] == "succeeded":
                    break
                if result["state"] in {"failed", "superseded"}:
                    raise RuntimeError("Draft failed")
                time.sleep(0.5)
            else:
                raise TimeoutError
            draft = api.get("drafts/" + result["result_id"]).raise_for_status().json()
            if draft["state"] != "proposed" or not draft["sources"]:
                raise RuntimeError("No grounded draft")
            receipt = create(
                path + "/reviews",
                {
                    "decision": "edit_approve",
                    "expected_version": 2,
                    "draft_id": draft["id"],
                    "final_text": "Could you confirm that both charges are posted so billing can review them?",
                },
            )
            engine = connect(settings)
            with engine.connect() as conn:
                if not conn.scalar(
                    text("""
                    SELECT count(*) FROM reviews r JOIN tickets t ON t.id=r.ticket_id JOIN citations c ON c.draft_id=r.draft_id
                    WHERE r.id=:rid AND t.status='resolved' AND r.actor_id=:actor
                """),
                    {"rid": receipt["review_id"], "actor": user["user"]},
                ):
                    raise RuntimeError("Missing review or citation")
            engine.dispose()
            print(
                "Verified local resolution with review and citation",
                receipt["review_id"],
            )
        finally:
            api.delete("sessions/current").raise_for_status()
