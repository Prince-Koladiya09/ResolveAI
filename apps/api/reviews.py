from uuid import UUID

from fastapi import APIRouter, Request
from sqlalchemy import text

from resolveai.proposal import current

from .auth import DB, Authenticated, Identity
from .errors import Problem
from .replay import Key, audit, replay
from .review_types import Correction, Decision, Draft, Receipt
from .tickets import clean, conflict, fetch

router = APIRouter(prefix="/api/v1")


def load_draft(conn, draft_id):
    row = (
        conn.execute(
            text("""
        SELECT d.*,r.model_name FROM drafts d JOIN runs r ON d.run_id=r.id WHERE d.id=:id
    """),
            {"id": draft_id},
        )
        .mappings()
        .first()
    )
    if not row:
        raise Problem(404, "not_found", "Draft not found.")
    sources = (
        conn.execute(
            text("""
        SELECT ci.*,c.heading,r.number AS revision,d.title,coalesce(d.active_revision_id=r.id,false) AS active
        FROM citations ci JOIN chunks c ON c.id=ci.chunk_id JOIN revisions r ON c.revision_id=r.id
        JOIN documents d ON d.id=r.document_id WHERE ci.draft_id=:id ORDER BY ci.rank
    """),
            {"id": draft_id},
        )
        .mappings()
        .all()
    )
    return {**row, "sources": [dict(s) for s in sources]}


@router.get("/drafts/{draft_id}")
def draft(draft_id: UUID, actor: Identity = Authenticated, conn=DB) -> Draft:
    return load_draft(conn, draft_id)


def authorized(ticket, actor):
    if actor.role != "admin" and actor.user != ticket.assignee_id:
        raise Problem(403, "forbidden", "Claim this ticket before reviewing it.")


def require(condition):
    if not condition:
        raise Problem(
            422, "invalid_review", "Check the decision, draft, reply and reason."
        )


@router.post("/tickets/{ticket_id}/reviews", status_code=201)
def review(
    request: Request,
    ticket_id: UUID,
    body: Decision,
    key: Key,
    actor: Identity = Authenticated,
    conn=DB,
) -> Receipt:
    def create():
        ticket = fetch(conn, ticket_id, True)
        authorized(ticket, actor)
        if body.expected_version != ticket.version or ticket.status != "in_review":
            conflict()
        decision = body.decision
        manual = decision == "manual_approve"
        reject = decision == "reject"
        require(manual == (body.draft_id is None))
        require(
            bool(body.final_text) == (decision in {"edit_approve", "manual_approve"})
        )
        if reject or manual:
            require(body.reason)
        reason = clean(body.reason) if body.reason else None
        final = clean(body.final_text) if body.final_text else None
        if not manual:
            item = load_draft(conn, body.draft_id)
            if (
                item["ticket_id"] != ticket_id
                or item["state"] != "proposed"
                or item["input_revision"] != ticket.message_revision
            ):
                conflict()
            if not current(
                conn,
                [{"id": s["chunk_id"], "text": s["excerpt"]} for s in item["sources"]],
            ):
                conflict()
            if decision == "approve":
                final = item["text"]
            if decision == "edit_approve":
                require(final != item["text"])
            changed = conn.execute(
                text(
                    "UPDATE drafts SET state=:state WHERE id=:id AND state='proposed'"
                ),
                {"id": body.draft_id, "state": "rejected" if reject else "approved"},
            )
            if not changed.rowcount:
                conflict()
        rid = conn.scalar(
            text("""
            INSERT INTO reviews(ticket_id,draft_id,actor_id,decision,final_text,reason,version_before)
            VALUES(:id,:draft,:actor,:decision,:final,:reason,:version) RETURNING id
        """),
            {
                "id": ticket_id,
                "draft": body.draft_id,
                "actor": actor.user,
                "decision": decision,
                "final": final,
                "reason": reason,
                "version": ticket.version,
            },
        )
        status = "in_review" if reject else "resolved"
        conn.execute(
            text(
                "UPDATE tickets SET version=version+1,status=:status,updated_at=now() WHERE id=:id"
            ),
            {"id": ticket_id, "status": status},
        )
        if not reject:
            conn.execute(
                text(
                    "UPDATE jobs SET state='superseded',lease_token=NULL,lease_until=NULL WHERE ticket_id=:id AND kind='draft' AND state IN ('running','queued')"
                ),
                ticket,
            )
            conn.execute(
                text(
                    "UPDATE drafts SET state='superseded' WHERE ticket_id=:id AND state='proposed'"
                ),
                ticket,
            )
        audit(
            request,
            conn,
            actor,
            "rejected" if reject else "resolved",
            ticket_id,
            review_id=str(rid),
            decision=decision,
        )
        return {"review_id": rid, "status": status, "version": ticket.version + 1}

    return replay(request, conn, actor, key, body, create)


@router.post("/tickets/{ticket_id}/corrections", status_code=201)
def correction(
    request: Request,
    ticket_id: UUID,
    body: Correction,
    actor: Identity = Authenticated,
    conn=DB,
):
    ticket = fetch(conn, ticket_id, True)
    authorized(ticket, actor)
    if body.input_revision != ticket.message_revision:
        conflict()
    labels = {
        "intent": {"billing", "refund", "delivery", "account", "technical", "other"},
        "priority": {"low", "medium", "high", "critical"},
        "sentiment": {"positive", "negative", "neutral"},
    }
    require(body.corrected_label in labels[body.task])
    params = {"id": ticket_id, "revision": body.input_revision, "task": body.task}
    original = conn.scalar(
        text("""
        SELECT label FROM predictions WHERE ticket_id=:id AND input_revision=:revision AND task=:task
        ORDER BY created_at DESC LIMIT 1
    """),
        params,
    )
    cid = conn.scalar(
        text("""
        INSERT INTO corrections(ticket_id,input_revision,task,original_label,corrected_label,reviewer_id,rationale)
        VALUES(:id,:revision,:task,:original,:label,:actor,:reason) RETURNING id
    """),
        {
            **params,
            "original": original or "unavailable",
            "label": body.corrected_label,
            "actor": actor.user,
            "reason": clean(body.rationale),
        },
    )
    audit(request, conn, actor, "corrected", ticket_id, correction_id=str(cid))
    return {"correction_id": cid}
