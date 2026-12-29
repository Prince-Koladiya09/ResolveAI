from datetime import datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, Query, Request
from itsdangerous import BadData, URLSafeSerializer
from sqlalchemy import text

from resolveai.redact import redact

from .auth import DB, Authenticated, Identity
from .errors import Problem
from .replay import Key, audit, replay
from .ticket_types import (
    Added,
    Created,
    Detail,
    Intent,
    Job,
    JobRequest,
    NewMessage,
    NewTicket,
    Page,
    Priority,
    Status,
    Ticket,
    Transition,
)

router = APIRouter(prefix="/api/v1")


def fetch(conn, ticket_id, lock=False, *, shared=False):
    row = (
        conn.execute(
            text(
                "SELECT * FROM tickets WHERE id=:id"
                + (" FOR UPDATE" if lock else " FOR SHARE" if shared else "")
            ),
            {"id": ticket_id},
        )
        .mappings()
        .first()
    )
    if not row:
        raise Problem(404, "not_found", "Ticket not found.")
    return row


def conflict():
    raise Problem(409, "stale_version", "Reload the ticket before continuing.")


def clean(value):
    result = redact(value)
    if not result:
        raise Problem(422, "invalid_fields", "Text must not be empty.")
    return result


def enqueue(conn, ticket, kind="analyze"):
    return (
        conn.execute(
            text("""
        INSERT INTO jobs(ticket_id,input_revision,kind,dedupe_key)
        VALUES(:id,:message_revision,:kind,:key)
        RETURNING id AS job_id,kind,state,result_id,error_code
    """),
            {**ticket, "kind": kind, "key": str(uuid4())},
        )
        .mappings()
        .one()
    )


def append(conn, ticket, message):
    return (
        conn.execute(
            text("""
        INSERT INTO messages(ticket_id,sequence,author_kind,body_redacted)
        VALUES(:id,:message_revision,'customer',:message) RETURNING *
    """),
            {**ticket, "message": clean(message)},
        )
        .mappings()
        .one()
    )


@router.post("/tickets", status_code=201)
def create_ticket(
    request: Request,
    body: NewTicket,
    key: Key,
    actor: Identity = Authenticated,
    conn=DB,
) -> Created:
    def create():
        subject = clean(body.subject)
        if len(subject) > 160:
            raise Problem(422, "invalid_fields", "Shorten the subject.")
        ref = uuid4().hex
        if body.customer_ref:
            import hmac

            ref = hmac.new(
                request.app.state.settings.session_secret.get_secret_value().encode(),
                body.customer_ref.encode(),
                "sha256",
            ).hexdigest()
        ticket = (
            conn.execute(
                text("""
            INSERT INTO tickets(subject_redacted,customer_ref) VALUES(:subject,:ref) RETURNING *
        """),
                {"subject": subject, "ref": ref},
            )
            .mappings()
            .one()
        )
        append(conn, ticket, body.message)
        audit(request, conn, actor, "created", ticket.id)
        return {"ticket": dict(ticket), "analysis_job_id": enqueue(conn, ticket).job_id}

    return replay(request, conn, actor, key, body, create)


@router.get("/tickets")
def inbox(
    request: Request,
    q: str = Query("", max_length=200),
    status: Status | None = None,
    intent: Intent | None = None,
    priority: Priority | None = None,
    assignee: UUID | None = None,
    cursor: str | None = Query(None, max_length=500),
    limit: int = Query(30, ge=1, le=100),
    actor: Identity = Authenticated,
    conn=DB,
) -> Page:
    signer = URLSafeSerializer(
        request.app.state.settings.session_secret.get_secret_value(), salt="queue"
    )
    where = ["true"]
    params = {"limit": limit + 1}
    if cursor is not None:
        try:
            stamp, ident = signer.loads(cursor)
            params.update(stamp=datetime.fromisoformat(stamp), ident=UUID(ident))
        except (BadData, ValueError, TypeError, AttributeError):
            raise Problem(422, "invalid_cursor", "Invalid page.") from None
        where.append("(t.created_at,t.id)<(:stamp,:ident)")
    if q.strip():
        params["query"] = clean(q).lower()
        where.append("""(strpos(lower(t.subject_redacted),:query)>0 OR EXISTS
            (SELECT 1 FROM messages WHERE ticket_id=t.id AND strpos(lower(body_redacted),:query)>0))""")
    if status:
        where.append("t.status=:status")
        params["status"] = status
    if assignee:
        where.append("t.assignee_id=:assignee")
        params["assignee"] = assignee
    for task, value in (("intent", intent), ("priority", priority)):
        if value:
            where.append(f"""(SELECT label FROM predictions WHERE ticket_id=t.id AND input_revision=t.message_revision
                AND task='{task}' ORDER BY created_at DESC,id DESC LIMIT 1)=:{task}""")
            params[task] = value
    sql = (
        "SELECT t.* FROM tickets t WHERE "
        + " AND ".join(where)
        + " ORDER BY t.created_at DESC,t.id DESC LIMIT :limit"
    )
    rows = conn.execute(text(sql), params).mappings().all()
    after = None
    if len(rows) > limit:
        last = rows[limit - 1]
        after = signer.dumps([last.created_at.isoformat(), str(last.id)])
    return Page(items=rows[:limit], next_cursor=after)


@router.get("/tickets/{ticket_id}")
def detail(ticket_id: UUID, actor: Identity = Authenticated, conn=DB) -> Detail:
    ticket = fetch(conn, ticket_id, shared=True)

    def rows(sql):
        return conn.execute(text(sql), ticket).mappings().all()

    return Detail(
        ticket=ticket,
        messages=rows("SELECT * FROM messages WHERE ticket_id=:id ORDER BY sequence"),
        predictions=rows("""SELECT DISTINCT ON (p.task) p.*,r.model_name,
           (SELECT corrected_label FROM corrections WHERE ticket_id=p.ticket_id AND task=p.task
             AND input_revision=p.input_revision ORDER BY created_at DESC LIMIT 1) AS corrected_label
           FROM predictions p JOIN runs r ON r.id=p.run_id
           WHERE p.ticket_id=:id AND p.input_revision=:message_revision AND p.job_id=(
             SELECT id FROM jobs WHERE ticket_id=:id AND input_revision=:message_revision
             AND kind='analyze' AND state='succeeded' ORDER BY created_at DESC,id DESC LIMIT 1)
           ORDER BY p.task,p.created_at DESC,p.id DESC"""),
        jobs=rows("""SELECT id AS job_id,kind,state,result_id,error_code FROM jobs
          WHERE ticket_id=:id AND input_revision=:message_revision ORDER BY created_at DESC LIMIT 10"""),
        drafts=[
            r.id
            for r in rows(
                "SELECT id FROM drafts WHERE ticket_id=:id AND input_revision=:message_revision ORDER BY created_at DESC"
            )
        ],
        reviews=rows(
            "SELECT * FROM reviews WHERE ticket_id=:id ORDER BY created_at DESC"
        ),
    )


@router.patch("/tickets/{ticket_id}")
def transition(
    request: Request,
    ticket_id: UUID,
    body: Transition,
    actor: Identity = Authenticated,
    conn=DB,
) -> Ticket:
    ticket = fetch(conn, ticket_id, True)
    if body.expected_version != ticket.version:
        conflict()
    allowed = {
        "claim": {"open"},
        "escalate": {"open", "in_review"},
        "resume": {"escalated"},
    }
    if ticket.status not in allowed[body.action]:
        conflict()
    if (
        ticket.status == "in_review"
        and ticket.assignee_id != actor.user
        and actor.role != "admin"
    ):
        raise Problem(403, "forbidden", "Only the assigned agent may escalate.")
    escalate = body.action == "escalate"
    reason = clean(body.reason or "") if escalate else None
    audit(request, conn, actor, body.action, ticket_id, reason=reason)
    return (
        conn.execute(
            text("""
        UPDATE tickets SET status=:status,assignee_id=:actor,version=version+1,updated_at=now()
        WHERE id=:id RETURNING *
    """),
            {
                "id": ticket_id,
                "actor": actor.user,
                "status": "escalated" if escalate else "in_review",
            },
        )
        .mappings()
        .one()
    )


@router.post("/tickets/{ticket_id}/messages", status_code=201)
def message(
    request: Request,
    ticket_id: UUID,
    body: NewMessage,
    key: Key,
    actor: Identity = Authenticated,
    conn=DB,
) -> Added:
    def create():
        if fetch(conn, ticket_id, True).version != body.expected_version:
            conflict()
        ticket = (
            conn.execute(
                text("""
            UPDATE tickets SET version=version+1,message_revision=message_revision+1,updated_at=now(),
            status=CASE WHEN status='resolved' THEN 'open' ELSE status END,
            assignee_id=CASE WHEN status='resolved' THEN NULL ELSE assignee_id END
            WHERE id=:id RETURNING *
        """),
                {"id": ticket_id},
            )
            .mappings()
            .one()
        )
        conn.execute(
            text("""
            UPDATE jobs SET state='superseded',lease_until=NULL,lease_token=NULL
            WHERE ticket_id=:id AND state IN ('running','queued')
        """),
            ticket,
        )
        conn.execute(
            text(
                "UPDATE drafts SET state='superseded' WHERE ticket_id=:id AND state IN ('proposed','abstained')"
            ),
            ticket,
        )
        audit(
            request, conn, actor, "message", ticket_id, revision=ticket.message_revision
        )
        return {
            "message": dict(append(conn, ticket, body.message)),
            "analysis_job_id": enqueue(conn, ticket).job_id,
        }

    return replay(request, conn, actor, key, body, create)


@router.post("/tickets/{ticket_id}/jobs", status_code=202)
def submit(
    request: Request,
    ticket_id: UUID,
    body: JobRequest,
    key: Key,
    actor: Identity = Authenticated,
    conn=DB,
) -> Job:
    def create():
        ticket = fetch(conn, ticket_id, True)
        if ticket.message_revision != body.input_revision:
            conflict()
        return dict(enqueue(conn, ticket, body.kind))

    return replay(request, conn, actor, key, body, create)


@router.get("/jobs/{job_id}")
def job(job_id: UUID, actor: Identity = Authenticated, conn=DB) -> Job:
    row = (
        conn.execute(
            text(
                "SELECT id AS job_id,kind,state,result_id,error_code FROM jobs WHERE id=:id"
            ),
            {"id": job_id},
        )
        .mappings()
        .first()
    )
    if not row:
        raise Problem(404, "not_found", "Job not found.")
    return row
