import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import text

from .redact import redact


def seed_tickets(conn):
    for case in json.loads(Path("data/fixtures/tickets.json").read_bytes()):
        uid = uuid5(NAMESPACE_URL, "resolveai/demo/" + str(case["id"]))
        created = conn.scalar(
            text("""
            INSERT INTO tickets(id,subject_redacted,customer_ref)
            VALUES(:id,:subject,:ref) ON CONFLICT(id) DO NOTHING RETURNING id
        """),
            {
                "id": uid,
                "subject": redact(case["subject"]),
                "ref": "demo-" + str(case["id"]),
            },
        )
        if created:
            conn.execute(
                text("""
                INSERT INTO messages(ticket_id,sequence,author_kind,body_redacted)
                VALUES(:id,1,'customer',:message)
            """),
                {"id": uid, "message": redact(case["message"])},
            )
            conn.execute(
                text("""
                INSERT INTO jobs(ticket_id,kind,input_revision,dedupe_key) VALUES(:id,'analyze',1,:key)
            """),
                {"id": uid, "key": f"demo-{uid}"},
            )
