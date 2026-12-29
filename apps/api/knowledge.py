import json
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Form, Query, Request, Response, UploadFile
from itsdangerous import BadData, URLSafeSerializer
from sqlalchemy import text

from resolveai.chunking import checksum, chunks, normalize
from resolveai.knowledge import enqueue_index, publish, stage
from resolveai.lexical import search
from resolveai.redact import redact

from .auth import DB, Authenticated, Identity, admin
from .errors import Problem
from .knowledge_types import Documents, Evidence, Preview, Results, Staged
from .replay import Key, audit, replay
from .ticket_types import Input

router = APIRouter(prefix="/api/v1")
Admin = Depends(admin)


class Action(Input):
    action: Literal["activate", "retry", "retire"]


def revision(conn, rid):
    row = (
        conn.execute(
            text("""
        SELECT r.*,d.title,j.state AS job_state,j.error_code FROM revisions r JOIN documents d ON r.document_id=d.id
        LEFT JOIN LATERAL (SELECT state,error_code FROM jobs WHERE revision_id=r.id ORDER BY created_at DESC LIMIT 1) j ON true
        WHERE r.id=:id
    """),
            {"id": rid},
        )
        .mappings()
        .first()
    )
    if not row:
        raise Problem(404, "not_found", "Revision not found.")
    return row


@router.post("/documents", status_code=201, response_model=Staged)
def upload(
    request: Request,
    key: Key,
    slug: Annotated[str, Form(pattern=r"^[a-z0-9-]{1,80}$")],
    title: Annotated[str, Form(min_length=1, max_length=160)],
    file: UploadFile,
    actor: Identity = Admin,
    conn=DB,
):
    if not (file.filename or "").lower().endswith((".txt", ".md", ".markdown")):
        raise Problem(422, "invalid_format", "Choose Markdown or plain text.")
    raw = file.file.read(2097153)
    try:
        body = normalize(raw)
        if not redact(title) or not next(chunks(body), None):
            raise ValueError
    except OverflowError:
        raise Problem(413, "too_large", "File exceeds 2 MiB.") from None
    except ValueError:
        raise Problem(422, "invalid_text", "Upload readable UTF-8 text.") from None

    def create():
        try:
            rid = stage(conn, slug, redact(title), body)
        except ValueError:
            raise Problem(
                409, "title_mismatch", "Use the existing document title."
            ) from None
        audit(request, conn, actor, "upload", rid, "revision")
        return {
            "revision_id": rid,
            "job_id": enqueue_index(conn, rid),
            "state": "staged",
        }

    return replay(
        request,
        conn,
        actor,
        key,
        json.dumps([slug, title, checksum(raw.decode())]).encode(),
        create,
    )


@router.get("/documents", response_model=Documents)
def listing(
    request: Request, cursor: str | None = None, actor: Identity = Admin, conn=DB
):
    signer = URLSafeSerializer(
        request.app.state.settings.session_secret.get_secret_value(), salt="documents"
    )
    where = ""
    params = {}
    if cursor is not None:
        try:
            params["id"] = UUID(signer.loads(cursor))
        except (BadData, ValueError, AttributeError):
            raise Problem(422, "invalid_cursor", "Invalid page.") from None
        where = (
            "WHERE (created_at,id)<(SELECT created_at,id FROM documents WHERE id=:id)"
        )
    docs = (
        conn.execute(
            text(
                "SELECT * FROM documents "
                + where
                + " ORDER BY created_at DESC,id DESC LIMIT 31"
            ),
            params,
        )
        .mappings()
        .all()
    )
    items = []
    for d in docs[:30]:
        versions = (
            conn.execute(
                text("""
            SELECT id,number,state FROM revisions WHERE document_id=:id ORDER BY number DESC
        """),
                d,
            )
            .mappings()
            .all()
        )
        items.append({**d, "revisions": [dict(r) for r in versions]})
    return {
        "items": items,
        "next_cursor": signer.dumps(str(docs[29].id)) if len(docs) > 30 else None,
    }


@router.get("/revisions/{rid}", response_model=Preview)
def preview(rid: UUID, page: int = Query(1, ge=1), actor: Identity = Admin, conn=DB):
    row = dict(revision(conn, rid))
    body = row.pop("text_redacted")
    saved = (
        conn.execute(
            text("""
        SELECT * FROM chunks WHERE revision_id=:rid ORDER BY ordinal LIMIT 11 OFFSET :offset
    """),
            {"rid": rid, "offset": (page - 1) * 10},
        )
        .mappings()
        .all()
    )
    parts = (
        [dict(p) for p in saved]
        if row["index_manifest"]
        else list(chunks(body))[(page - 1) * 10 : page * 10 + 1]
    )
    return {**row, "chunks": parts[:10], "more": len(parts) > 10}


@router.post("/revisions/{rid}/actions")
def action(
    request: Request,
    response: Response,
    rid: UUID,
    body: Action,
    actor: Identity = Admin,
    conn=DB,
):
    row = revision(conn, rid)
    if body.action == "retry":
        conn.execute(text("SELECT id FROM revisions WHERE id=:id FOR UPDATE"), row)
        row = revision(conn, rid)
        if row.job_state != "failed" or row.state != "staged":
            raise Problem(409, "not_retryable", "Only failed indexing can be retried.")
        response.status_code = 202
        result = {"job_id": enqueue_index(conn, rid)}
    else:
        try:
            publish(conn, rid, body.action == "activate")
        except ValueError:
            raise Problem(
                409,
                "invalid_index",
                "Verify the revision state and index before publishing.",
            ) from None
        result = {"state": "active" if body.action == "activate" else "retired"}
    audit(request, conn, actor, body.action, rid, "revision")
    return result


@router.get("/chunks/{chunk_id}", response_model=Evidence)
def evidence(chunk_id: UUID, actor: Identity = Authenticated, conn=DB):
    row = (
        conn.execute(
            text("""
        SELECT c.*,c.text AS excerpt,r.number AS revision,d.title,
        coalesce(d.active_revision_id=r.id AND r.state='active',false) AS active
        FROM chunks c JOIN revisions r ON r.id=c.revision_id JOIN documents d ON d.id=r.document_id
        WHERE c.id=:id AND r.state IN ('active','retired')
    """),
            {"id": chunk_id},
        )
        .mappings()
        .first()
    )
    if not row:
        raise Problem(404, "not_found", "Evidence not found.")
    return dict(row)


@router.get("/search", response_model=Results)
def lookup(
    q: str = Query(min_length=1, max_length=500),
    actor: Identity = Authenticated,
    conn=DB,
):
    return {"items": search(conn, redact(q))}
