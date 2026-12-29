from sqlalchemy import text


def claim(engine):
    with engine.begin() as conn:
        conn.execute(
            text("""
            UPDATE jobs SET state='failed',error_code='lease_exhausted',lease_token=null,lease_until=null,lease_expiries=lease_expiries+1
            WHERE state='running' AND lease_until<=now() AND attempts>=3
        """)
        )
        return (
            conn.execute(
                text("""
            WITH candidate AS (
                SELECT id FROM jobs WHERE attempts<3 AND
                ((state='queued' AND (attempts=0 OR next_run_at<=now())) OR (state='running' AND lease_until<=now()))
                ORDER BY next_run_at,id FOR UPDATE SKIP LOCKED LIMIT 1
            )
            UPDATE jobs j SET state='running',lease_token=gen_random_uuid(),lease_until=now()+interval '30 seconds',
                attempts=attempts+1,lease_expiries=lease_expiries+(j.state='running')::int,
                error_code=null FROM candidate WHERE j.id=candidate.id RETURNING j.*
        """)
            )
            .mappings()
            .first()
        )


def heartbeat(engine, job):
    with engine.begin() as conn:
        return (
            conn.execute(
                text("""
            UPDATE jobs SET lease_until=clock_timestamp()+interval '30 seconds'
            WHERE id=:id AND lease_token=:lease_token AND lease_until>clock_timestamp()
        """),
                job,
            ).rowcount
            == 1
        )


def fail(engine, job, code, transient=True):
    with engine.begin() as conn:
        conn.execute(
            text("""
            UPDATE jobs SET state=CASE WHEN :retry AND attempts<3 THEN 'queued' ELSE 'failed' END,
            error_code=:code,next_run_at=now()+interval '1 second'*power(2,attempts),
            lease_until=null,lease_token=null
            WHERE id=:id AND lease_token=:lease_token AND lease_until>clock_timestamp()
        """),
            {**job, "code": code, "retry": transient},
        )


def finish(engine, job, persist):
    with engine.begin() as conn:
        revision = None
        if job.ticket_id:
            revision = conn.scalar(
                text(
                    "SELECT message_revision FROM tickets WHERE id=:ticket_id FOR UPDATE"
                ),
                job,
            )
        owned = conn.scalar(
            text("""
            SELECT id FROM jobs WHERE id=:id AND lease_token=:lease_token AND lease_until>clock_timestamp()
            FOR UPDATE
        """),
            job,
        )
        if not owned:
            return False
        stale = revision != job.input_revision
        result = None if stale else persist(conn)
        changed = conn.execute(
            text("""
            UPDATE jobs SET state=:state,result_id=:result,lease_token=null,lease_until=null
            WHERE id=:id AND lease_token=:lease_token AND lease_until>clock_timestamp()
        """),
            {**job, "state": "superseded" if stale else "succeeded", "result": result},
        )
        if not changed.rowcount:
            conn.rollback()
            return False
        return not stale
