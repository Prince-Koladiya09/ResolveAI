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
            return finish(engine, job, lambda conn: persist(conn, job, proposal))
        fail(engine, job, "service_unavailable", False)
    except ValueError:
        fail(engine, job, "invalid_input", False)
    except Exception:  # noqa: BLE001 - isolate job failures and redact exception details
        logging.getLogger(__name__).error("job failed id=%s kind=%s", job.id, job.kind)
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
