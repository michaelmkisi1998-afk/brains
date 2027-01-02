"""What the researcher's screens send and get. The phone's part is in sync_schemas.py."""

from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from core.bodies import Body

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
Decision = Literal["accepted", "flagged", "set_aside"]
RecordState = Literal["new", "review", "conflict", "accepted", "flagged", "set_aside"]
"""new: nothing is wrong with it. review: something is marked, so the researcher should look.
conflict: there is another copy, and the researcher must choose one."""


class OperatorName(Body):
    name: Name


class GiveForm(Body):
    instrument_id: UUID
    number: Annotated[int, Field(ge=1, le=1_000_000)]
    """The published version. It takes the place of an earlier version of the same form."""
    target: Annotated[int, Field(ge=1, le=1_000_000)] | None = None


class FormOfOperator(BaseModel):
    instrument_id: UUID
    title: str
    number: int
    target: int | None
    given_at: datetime
    ended_at: datetime | None
    """Taken back, or replaced by another version. Its records are still accepted."""
    open: bool
    """Whether new records can be made with it."""


class OperatorShown(BaseModel):
    id: UUID
    number: int
    """By the order in which they were added. Exports show this instead of the name."""
    name: str
    state: Literal["waiting", "active", "paused", "stood_down"]
    """waiting: no phone has joined yet. paused: BRAINS itself stopped the account."""
    created_at: datetime
    joined_at: datetime | None
    stood_down_at: datetime | None
    late_until: datetime | None
    """Until then, finished records of an operator who was stood down still arrive."""
    last_sent_at: datetime | None
    forms: list[FormOfOperator]


class Operators(BaseModel):
    items: list[OperatorShown]
    """By name."""


class JoinCode(BaseModel):
    code: str
    """Shown once. BRAINS keeps no copy, and a new code ends this one."""
    expires_at: datetime


class PhoneShown(BaseModel):
    id: UUID
    platform: Literal["android", "ios"]
    app_version: str | None
    joined_at: datetime
    last_seen_at: datetime
    cut_off_at: datetime | None
    late_until: datetime | None


class Phones(BaseModel):
    items: list[PhoneShown]
    """The newest first."""


class RecordLine(BaseModel):
    id: UUID
    copy_of: UUID | None
    """The first copy, if this one came later with the same ID and other content."""
    instrument_id: UUID
    number: int
    """The version of the form."""
    operator_id: UUID
    record_number: str | None
    same_number: bool
    """Another record of this form has the same study number."""
    consent: bool | None
    """False: the person refused, and there are no answers. Null: the form does not ask."""
    state: RecordState
    late: bool
    """It arrived after the operator or the phone was stopped."""
    faults: int
    started_at: datetime | None
    completed_at: datetime | None
    """By the clock of the phone."""
    received_at: datetime


class Records(BaseModel):
    items: list[RecordLine]
    """The last to arrive first."""
    next: UUID | None


class Fault(BaseModel):
    key: str
    """The question. Empty if it is about the whole record."""
    what: str
    """A code of the form rules (required, type, min, max, future, choice ...), or one of these:
    consent: the phone did not say whether the person agreed, so no answer was kept.
    unknown: it had answers to questions that the form does not have.
    letter: something in it cannot be saved, and was taken out.
    left_out: it had answers that were not asked, or a sum with another result.
    time: a time is missing its place or cannot be right.
    too_big: more rows or files than a record can have, so none of its answers are shown.
    After the last five, the text as it was sent is kept too, encrypted.
    more: there are more faults than are written down."""
    row: int | None = None


class MediaShown(BaseModel):
    id: UUID
    question_key: str
    identifying: bool
    """If so, it opens only with the names."""
    state: Literal["needed", "checking", "arrived", "refused"]
    reason: str | None
    row: int | None
    """In a repeat group: which row it belongs to, from 0. Not told of an identifying one."""


class ReviewShown(BaseModel):
    decision: Decision
    reason: str
    created_at: datetime


class RecordShown(RecordLine):
    app_version: str | None
    answers: dict[str, Any]
    """Without those that say who a person is."""
    closed: list[str]
    """Only in the owner's look: questions that another version of the form marks as identifying.
    Their answers are left out here too."""
    fault_list: list[Fault]
    media: list[MediaShown]
    reviews: list[ReviewShown]
    """The newest first."""
    copies: list[UUID]
    """All copies of this record, the first one first. Empty if there is only this one."""
    same_number_ids: list[UUID]


class IdentifyingAnswer(BaseModel):
    question_key: str
    value: Any
    """Inside a repeat group: a list of [row, answer], where the first row is 0."""


class MediaLink(BaseModel):
    media_id: UUID
    question_key: str
    url: str
    expires_at: datetime


class Identity(BaseModel):
    answers: list[IdentifyingAnswer]
    media: list[MediaLink]
    sent_text: str | None
    """The record exactly as the phone sent it. Only if the answers do not hold all of it."""


class MediaOpened(BaseModel):
    url: str
    expires_at: datetime


class NewReview(Body):
    decision: Decision
    reason: Reason


class ChosenCopy(Body):
    keep: UUID
    """The ID of the copy that counts. The others are set aside, and stay as they are."""
    seen: Annotated[list[UUID], Field(min_length=1, max_length=1000)]
    """Every copy that the researcher was shown. One that came later is never set aside unseen."""
    reason: Reason


class CountLine(BaseModel):
    instrument_id: UUID
    operator_id: UUID
    received: int
    """Refusals included. Another copy of the same record is not counted."""
    refused_consent: int
    waiting: int
    """For review, or in conflict."""
    set_aside: int
    last_received_at: datetime


class Counts(BaseModel):
    items: list[CountLine]


class DayLine(BaseModel):
    day: date
    received: int
    """Refusals included. Another copy of the same record is not counted."""


class Days(BaseModel):
    time_zone: str
    """Where each day begins and ends."""
    items: list[DayLine]
    """Every day up to today, the oldest first, also those with nothing."""
