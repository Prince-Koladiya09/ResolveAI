from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from .review_types import History

Status = Literal["open", "in_review", "escalated", "resolved"]
Intent = Literal["billing", "refund", "delivery", "account", "technical", "other"]
Priority = Literal["low", "medium", "high", "critical"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class NewTicket(Input):
    subject: str = Field(min_length=1, max_length=160)
    message: str = Field(min_length=1, max_length=8000)
    customer_ref: str | None = Field(default=None, max_length=100)


class Change(Input):
    expected_version: int = Field(ge=1, strict=True)


class Transition(Change):
    action: Literal["claim", "resume", "escalate"]
    reason: str | None = Field(default=None, max_length=1000)


class NewMessage(Change):
    message: str = Field(min_length=1, max_length=8000)


class JobRequest(Input):
    kind: Literal["analyze", "draft"]
    input_revision: int = Field(ge=1, strict=True)


class Ticket(BaseModel):
    id: UUID
    subject_redacted: str
    customer_ref: str
    status: Status
    assignee_id: UUID | None
    version: int
    message_revision: int
    created_at: datetime
    updated_at: datetime


class Created(BaseModel):
    ticket: Ticket
    analysis_job_id: UUID


class Message(BaseModel):
    id: UUID
    sequence: int
    author_kind: str
    body_redacted: str
    created_at: datetime


class Added(BaseModel):
    message: Message
    analysis_job_id: UUID


class Page(BaseModel):
    items: list[Ticket]
    next_cursor: str | None


class Job(BaseModel):
    job_id: UUID
    kind: str
    state: str
    result_id: UUID | None
    error_code: str | None


class Prediction(BaseModel):
    run_id: UUID
    corrected_label: str | None
    task: str
    label: str
    confidence: float | None
    reasons_json: list[str]
    model_name: str
    created_at: datetime


class Detail(BaseModel):
    escalation_probability: float | None = None
    ticket: Ticket
    messages: list[Message]
    predictions: list[Prediction]
    jobs: list[Job]
    drafts: list[UUID]
    reviews: list[History]
