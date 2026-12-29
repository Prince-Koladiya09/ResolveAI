import logging
import time
from functools import partial
from threading import Event, Thread

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from resolveai.config import Settings
from resolveai.db import connect
from resolveai.dense import retrieve
from resolveai.inference import classify, persist_predictions
from resolveai.knowledge import index
from resolveai.leases import claim, fail, finish, heartbeat
from resolveai.ollama import generate
from resolveai.proposal import persist, prepare
from resolveai.telemetry import event


def unavailable(conn, job):
    run = conn.scalar(
        text("""
        INSERT INTO runs(task,model_name,stage,commit_sha)
        VALUES ('analysis','unavailable','disabled','unavailable') RETURNING id
    """)
    )
    return conn.scalar(
        text("""
        INSERT INTO predictions(ticket_id,input_revision,task,run_id,label,reasons_json,job_id)
        VALUES(:ticket_id,:input_revision,'analysis',:run,'unavailable','["No model configured"]',:id)
        RETURNING id
    """),
        {**job, "run": run},
    )


def process(engine, job, settings=None):
    started = time.perf_counter()
    outcome = None
    meta = {}
    try:
        outcome = execute(engine, job, settings, meta)
        return outcome
    finally:
        event(
            job.kind,
            started,
            job_id=job.id,
            status="succeeded"
            if outcome
            else "discarded"
            if outcome is False
            else "failed",
            **meta,
        )


def execute(engine, job, settings, meta):
    def renew():
        while not done.wait(8):
            try:
                if not heartbeat(engine, job):
                    break
            except SQLAlchemyError:
                break

    done = Event()
    thread = Thread(target=renew, daemon=True)
    thread.start()
    try:
        if job.kind == "index":
            return finish(engine, job, lambda conn: index(conn, job.revision_id))
        if job.kind == "analyze":
            outputs = classify(engine, job, settings or Settings())
            if outputs:
                meta["revision"] = [str(o["run"]) for o in outputs]
                return finish(
                    engine, job, lambda conn: persist_predictions(conn, job, outputs)
                )
            return finish(engine, job, lambda conn: unavailable(conn, job))
        if job.kind == "draft":
            dense = None
            if settings and settings.dense_enabled:
                dense = partial(retrieve, engine, settings)
            generator = (
                partial(generate, settings) if settings and settings.model_id else None
            )
            proposal = prepare(engine, job, dense=dense, generator=generator)
            meta["revision"] = (proposal.generation or {}).get(
                "digest", "extractive-v1"
            )
            if proposal.mode == "extractive_fallback":
                meta["error"] = "generator_unavailable"
            return finish(engine, job, lambda conn: persist(conn, job, proposal))
        meta["error"] = "service_unavailable"
        fail(engine, job, "service_unavailable", False)
    except ValueError:
        meta["error"] = "invalid_input"
        fail(engine, job, "invalid_input", False)
    except Exception:  # noqa: BLE001 - isolate job failures and redact exception details
        meta["error"] = "processing_failure"
        fail(engine, job, "processing_failure")
    finally:
        done.set()
        thread.join(timeout=3)


def main():
    settings = Settings()
    engine = connect(settings)
    while True:
        try:
            job = claim(engine)
            if job:
                process(engine, job, settings)
            else:
                time.sleep(0.5)
        except SQLAlchemyError:
            logging.getLogger(__name__).warning("database unavailable")
            time.sleep(3)


if __name__ == "__main__":
    main()
