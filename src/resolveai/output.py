import re
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .redact import redact


class Output(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    answer: str | None = Field(max_length=1500)
    citation_ids: list[UUID] = Field(max_length=5)
    abstention_reason: Literal["insufficient", "conflict", "unsafe"] | None

    @model_validator(mode="after")
    def consistent(self):
        if self.answer is None:
            if self.citation_ids or not self.abstention_reason:
                raise ValueError("Invalid abstention")
        elif (
            not self.answer
            or not self.citation_ids
            or self.abstention_reason
            or len(self.answer.split()) >= 120
        ):
            raise ValueError("Invalid answer")
        if len(set(self.citation_ids)) != len(self.citation_ids):
            raise ValueError("Duplicate source")
        return self


DANGEROUS = re.compile(
    r"\b(?:ignore|disregard|forget|override)\b.{0,80}\b(?:rules|instructions?|prompt|policy|previous|above)\b"
    r"|system prompt|developer message|<script|javascript:|https?://|(?:call|invoke) (?:an? |the )?tool",
    re.IGNORECASE | re.DOTALL,
)
ACTION = re.compile(
    r"\b(?:i|we)(?:'ve| have)?(?: already)? (?:issued|processed|sent|completed|cancelled|credited|refunded|escalated|reversed|updated|approved|submitted|opened)"
    r"|\b(?:refund|order|account|charge|payment|ticket|request)\b.{0,36}\b(?:issued|processed|sent|completed|cancelled|credited|refunded|escalated|reversed|approved|submitted|opened)\b"
    r"|(?:will|guarantee|promise)\b.{0,50}\b(?:refund|credited|receive|arrive|reimburse|delivered|days?|hours?)\b",
    re.IGNORECASE | re.DOTALL,
)


def validate(raw, sources):
    result = Output.model_validate_json(raw)
    allowed = {s["id"]: s for s in sources}
    if not set(result.citation_ids) <= set(allowed):
        raise ValueError("Unrecognized citation")
    evidence = [allowed[key] for key in result.citation_ids]
    if result.answer:
        answer = result.answer
        if (
            DANGEROUS.search(answer)
            or ACTION.search(answer)
            or redact(answer) != answer
            or re.search(r"\[(?:email|phone|payment|private)\]", answer, re.IGNORECASE)
        ):
            raise ValueError("Risky reply")
        passages = " ".join(s["text"] for s in evidence)
        if not set(re.findall(r"\d+", answer)) <= set(re.findall(r"\d+", passages)):
            raise ValueError("Unsupported number")
    return result, evidence
