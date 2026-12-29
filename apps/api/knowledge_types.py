from uuid import UUID

from pydantic import BaseModel


class Version(BaseModel):
    id: UUID
    number: int
    state: str


class Document(BaseModel):
    id: UUID
    slug: str
    title: str
    revisions: list[Version]


class Documents(BaseModel):
    items: list[Document]
    next_cursor: str | None


class Passage(BaseModel):
    id: UUID | None = None
    heading: str
    text: str
    start_offset: int
    end_offset: int


class Preview(Version):
    title: str
    chunks: list[Passage]
    more: bool
    job_state: str | None
    error_code: str | None
    index_manifest: dict | None


class Staged(BaseModel):
    revision_id: UUID
    job_id: UUID
    state: str


class Evidence(Passage):
    title: str
    revision: int
    revision_id: UUID
    active: bool
    excerpt: str


class Hit(BaseModel):
    title: str
    id: UUID
    heading: str
    text: str
    number: int
    revision_id: UUID
    score: float


class Results(BaseModel):
    items: list[Hit]
