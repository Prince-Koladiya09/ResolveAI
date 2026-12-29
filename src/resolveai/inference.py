from functools import lru_cache

from psycopg.types.json import Jsonb
from sqlalchemy import text

from .linear import LinearModel


@lru_cache(maxsize=4)
def model(directory, digest, task):
    return LinearModel(
        (directory / "models" / (digest + ".json")).read_bytes(), digest, task
    )


def classify(engine, job, settings):
    with engine.connect() as conn:
        runs = (
            conn.execute(
                text("""
            SELECT DISTINCT ON (task) id,task,checksum FROM runs
            WHERE task IN ('intent','sentiment') AND stage='active' ORDER BY task,created_at DESC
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
        artifact = model(settings.artifact_dir, run.checksum, run.task)
        label, reasons = artifact.predict(" ".join(messages))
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
    engine.dispose()
