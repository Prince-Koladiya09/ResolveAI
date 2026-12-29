from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from itsdangerous import BadData, URLSafeSerializer
from pydantic import BaseModel
from sqlalchemy import text

from .auth import DB, admin
from .errors import Problem

router = APIRouter(prefix="/api/v1", dependencies=[Depends(admin)])


class Run(BaseModel):
    id: UUID
    task: str
    created_at: datetime
    model_name: str
    stage: str
    dataset_hash: str | None
    checksum: str | None
    commit_sha: str
    config_json: dict
    metrics_json: dict


class Runs(BaseModel):
    items: list[Run]
    next_cursor: str | None
    decisions: dict[str, int]
    drafts: int
    abstentions: int


class Evaluation(BaseModel):
    id: UUID
    created_at: datetime
    split: str
    release: str | None
    metrics: dict


class Report(Run):
    evaluations: list[Evaluation]


@router.get("/runs")
def runs(
    request: Request,
    cursor: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    conn=DB,
) -> Runs:
    signer = URLSafeSerializer(
        request.app.state.settings.session_secret.get_secret_value(), salt="runs"
    )
    sql = "SELECT * FROM runs WHERE task IN ('intent','sentiment','priority')"
    params = {"limit": limit + 1}
    if cursor:
        try:
            stamp, key = signer.loads(cursor)
            params.update(stamp=datetime.fromisoformat(stamp), key=UUID(key))
        except (ValueError, BadData, TypeError, AttributeError):
            raise Problem(422, "invalid_cursor", "Invalid page.") from None
        sql += " AND (created_at,id)<(:stamp,:key)"
    rows = (
        conn.execute(
            text(sql + " ORDER BY created_at DESC,id DESC LIMIT :limit"), params
        )
        .mappings()
        .all()
    )
    after = None
    if len(rows) > limit:
        last = rows[limit - 1]
        after = signer.dumps([last.created_at.isoformat(), str(last.id)])
    decisions = dict(
        conn.execute(
            text("SELECT decision,count(*) FROM reviews GROUP BY decision")
        ).all()
    )
    total, abstained = conn.execute(
        text("SELECT count(*),count(abstention_reason) FROM drafts")
    ).one()
    return Runs(
        items=rows[:limit],
        next_cursor=after,
        decisions=decisions,
        drafts=total,
        abstentions=abstained,
    )


@router.get("/runs/{run_id}")
def detail(run_id: UUID, conn=DB) -> Report:
    row = (
        conn.execute(text("SELECT * FROM runs WHERE id=:id"), {"id": run_id})
        .mappings()
        .first()
    )
    if not row:
        raise Problem(404, "not_found", "Unknown run.")
    entries = (
        conn.execute(
            text("SELECT * FROM evaluations WHERE run_id=:id ORDER BY created_at DESC"),
            row,
        )
        .mappings()
        .all()
    )
    return Report(**row, evaluations=entries)
