import re
from functools import lru_cache

from psycopg.types.json import Jsonb
from sqlalchemy import text

from .linear import LinearModel
from .priority import priority
from .tone import heuristic


@lru_cache(maxsize=4)
def model(directory, digest, task):
    if not re.fullmatch("[a-f0-9]{64}", digest):
        raise ValueError("Malformed checksum")
    return LinearModel(
        (directory / "models" / (digest + ".json")).read_bytes(), digest, task
    )


def route(artifact, query):
    label, reasons = artifact.predict(query)
    duplicate = re.search(
        r"\b(charged twice|double charged|duplicate (?:charge|debit|payment)s?|two posted charges)\b",
        query,
        re.IGNORECASE,
    )
    if (
        artifact.p["task"] == "intent"
        and duplicate
        and not re.search(r"\b(refund|return)\b", query, re.IGNORECASE)
    ):
        return "billing", [
            "Rule · duplicate charge investigation",
            f"Statistical prediction before rule: {label}",
        ]
    return label, reasons


def classify(engine, job, settings):
    with engine.connect() as conn:
        runs = (
            conn.execute(
                text("""
            SELECT DISTINCT ON (task) id,task,checksum FROM runs
            WHERE (task IN ('intent','sentiment') AND stage='active')
               OR (task='priority' AND stage='rules')
               OR (task='sentiment' AND stage='heuristic')
               OR (task='intent' AND stage='disabled')
            ORDER BY task,(stage='active') DESC,created_at DESC
        """)
            )
            .mappings()
            .all()
        )
        messages = conn.scalars(
            text("""
            SELECT body_redacted FROM messages WHERE ticket_id=:ticket_id AND sequence<=:input_revision ORDER BY sequence
        """),
            job,
        ).all()
    outputs = []
    for run in runs:
        query = " ".join(messages)
        if run.task == "priority":
            label, reasons = priority(query)
        elif run.task == "sentiment" and not run.checksum:
            label, reasons = heuristic(query)
        elif not run.checksum:
            label, reasons = "unavailable", ["No model configured"]
        else:
            artifact = model(settings.artifact_dir, run.checksum, run.task)
            label, reasons = route(artifact, query)
        outputs.append(
            {"run": run.id, "task": run.task, "label": label, "reasons": Jsonb(reasons)}
        )
    return outputs


def persist_predictions(conn, job, outputs):
    result = None
    for output in outputs:
        result = conn.scalar(
            text("""
            INSERT INTO predictions(ticket_id,input_revision,task,run_id,label,reasons_json,job_id)
            VALUES(:ticket_id,:input_revision,:task,:run,:label,:reasons,:id) RETURNING id
        """),
            {**job, **output},
        )
    return result


def activate(settings, run_id):
    from .db import connect

    engine = connect(settings)
    with engine.begin() as conn:
        run = (
            conn.execute(
                text("SELECT * FROM runs WHERE id=:id FOR UPDATE"), {"id": run_id}
            )
            .mappings()
            .one()
        )
        if run.stage != "candidate" or run.task not in ("intent", "sentiment"):
            raise ValueError("Expected a pending classifier")
        metrics = run.metrics_json
        if metrics["candidates"][metrics["selected"]]["macro_f1"] < 0.8:
            raise ValueError("Validation macro F1 below promotion threshold")
        model(settings.artifact_dir, run.checksum, run.task)
        conn.execute(text("SELECT pg_advisory_xact_lock(784301)"))
        conn.execute(
            text(
                "UPDATE runs SET stage='archived' WHERE task=:task AND stage='active'"
            ),
            run,
        )
        conn.execute(text("UPDATE runs SET stage='active' WHERE id=:id"), run)
        if settings.profile == "demo":
            conn.execute(
                text("""
                INSERT INTO jobs(ticket_id,input_revision,kind,dedupe_key)
                SELECT id,message_revision,'analyze',concat('activate-',cast(:id as text),'-',id)
                FROM tickets WHERE customer_ref LIKE 'demo-%' AND status='open'
                ON CONFLICT(dedupe_key) DO NOTHING
            """),
                run,
            )
    engine.dispose()
