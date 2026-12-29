from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class Source(BaseModel):
    chunk_id: UUID
    excerpt: str
    heading: str
    title: str
    revision: int
    active: bool
    score: float


class Draft(BaseModel):
    id: UUID
    input_revision: int
    mode: str
    text: str | None
    abstention_reason: str | None
    state: str
    model_name: str
    run_id: UUID
    created_at: datetime
    sources: list[Source]


class History(BaseModel):
    actor_id: UUID
    decision: str
    final_text: str | None
    draft_id: UUID | None
    reason: str | None
    created_at: datetime


class Decision(BaseModel, extra="forbid", str_strip_whitespace=True):
    expected_version: int = Field(ge=1, strict=True)
    draft_id: UUID | None = None
    decision: Literal["approve", "edit_approve", "reject", "manual_approve"]
    final_text: str | None = Field(default=None, max_length=8000)
    reason: str | None = Field(default=None, max_length=1000)


class Receipt(BaseModel):
    review_id: UUID
    status: str
    version: int


class Correction(BaseModel, extra="forbid", str_strip_whitespace=True):
    input_revision: int = Field(ge=1)
    task: Literal["intent", "priority", "sentiment"]
    corrected_label: str
    rationale: str = Field(min_length=1, max_length=1000)
