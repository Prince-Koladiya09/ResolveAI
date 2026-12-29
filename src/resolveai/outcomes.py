"""Validate de-identified outcome coverage without building a training dataset."""

from datetime import timedelta
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    at: AwareDatetime
    actor: Literal["human", "automation"]


class Outcome(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    key: str = Field(pattern=r"^[a-f0-9]{64}$")
    source: Literal["synthetic", "historical"]
    created: AwareDatetime
    observed_until: AwareDatetime
    complete: bool = Field(strict=True)
    escalations: list[Event]


def outcome(row):
    end = row.created + timedelta(hours=24)
    if row.source != "historical":
        return "synthetic"
    if row.observed_until < row.created or any(
        e.at < row.created or e.at > row.observed_until for e in row.escalations
    ):
        return "inconsistent_timeline"
    if not row.complete or row.observed_until < end:
        return "incomplete"
    return (
        "positive"
        if any(e.actor == "human" and e.at <= end for e in row.escalations)
        else "negative"
    )
