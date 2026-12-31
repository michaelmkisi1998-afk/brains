"""What a phone sends and gets. Old phones stay in use for months, so this may only grow."""

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, SkipValidation, StringConstraints, field_validator

from core.bodies import Body
from core.files import FieldType

Sha = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Key = Annotated[str, StringConstraints(max_length=100)]


class Join(Body):
    code: Annotated[str, StringConstraints(min_length=1, max_length=50)]
    phone_secret: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{43,100}$")]
    """32 random bytes or more, made and saved by the phone before it asks. If the answer is lost,
    the same code with the same secret gets the same token again."""
    platform: Literal["android", "ios"]
    app_version: Annotated[str, StringConstraints(max_length=50)] | None = None


class Joined(BaseModel):
    token: str
    """Send it with every request: "Authorization: Bearer ..."."""
    operator_id: UUID
    operator_name: str
    study: str


class SendingLimits(BaseModel):
    records: int
    """In one batch."""
    record_bytes: int
    batch_bytes: int
    media_bytes: int
    group_rows: int
    """In one repeat group."""
    group_answers: int
    """Rows times questions, in all groups of a record together."""
    record_files: int
    """A record with more of any of these three is saved, but only as a text, and its files are
    never asked for. So the app stops the operator before that."""


class PhoneForm(BaseModel):
    id: UUID
    """The ID of this version. A record names it as "form"."""
    instrument_id: UUID
    title: str
    kind: str
    number: int
    checksum: str
    """The definition is needed again only if this is not the one that the phone has."""
    target: int | None
    open: bool
    """If not, no new record may begin. Records that were made with it are still accepted."""


class WhoAmI(BaseModel):
    operator_id: UUID
    operator_name: str
    study: str
    state: Literal["active", "stopped"]
    """stopped: no new records, but those on the phone may be sent until `send_until`."""
    send_until: datetime | None
    maintenance: str
    """What to show while BRAINS is closed. Records may be sent even then."""
    forms: list[PhoneForm]
    limits: SendingLimits


class PhoneFormShown(PhoneForm):
    definition: dict[str, Any]
    """The checksum is the SHA-256 of this as JSON, with sorted names and no spaces."""


class SentRecord(Body):
    id: UUID
    sha256: Sha
    """Of `text`, as UTF-8."""
    text: str
    """The record exactly as the phone stored it: JSON with id, form, consent, answers, started_at,
    completed_at and app_version. Times are the phone's own, with their distance from UTC."""


class Batch(Body):
    records: Annotated[list[SkipValidation[SentRecord]], Field(min_length=1)]

    @field_validator("*", mode="before")
    @classmethod
    def _can_be_saved(cls, value: Any) -> Any:
        """Each record is checked on its own, so that a bad one never holds up the others."""
        return value


class MediaStanding(BaseModel):
    question_key: str
    sha256: str
    state: Literal["needed", "checking", "arrived", "refused"]
    """refused: the file itself is bad, so sending it again does not help, except with another type
    if the type was wrong. It is only on the phone."""
    reason: str | None


class RecordStanding(BaseModel):
    id: UUID | None
    sha256: str | None
    complete: bool
    """Safe to clear from the phone: the record and all its files are at base."""
    media: list[MediaStanding]


RefusedFor = Literal["damaged", "too_large", "unknown_form", "id_taken"]


class RecordAnswer(RecordStanding):
    status: Literal["accepted", "already_saved", "conflict", "refused", "try_again"]
    """conflict: saved beside another copy, and the researcher decides.
    refused: not saved, so keep it. try_again: something went wrong at base, so send it later."""
    reason: RefusedFor | None = None
    marked: bool = False
    """The researcher will look at it."""


class BatchAnswer(BaseModel):
    results: list[RecordAnswer]
    """In the order in which they were sent."""


class RecordName(Body):
    id: UUID
    sha256: Sha


class AskStanding(Body):
    records: Annotated[list[RecordName], Field(min_length=1, max_length=50)]


class StandingLine(RecordStanding):
    saved: bool


class Standings(BaseModel):
    results: list[StandingLine]


class MediaName(Body):
    record_id: UUID
    record_sha256: Sha
    question_key: Key
    sha256: Sha


class AskUpload(MediaName):
    type: FieldType
    bytes: Annotated[int, Field(ge=1, strict=True)]


class Upload(BaseModel):
    url: str
    expires_at: datetime


class MediaAnswer(MediaStanding):
    upload: Upload | None
    """Send the file here with PUT, then confirm it. Empty if it is not needed."""
    complete: bool
    """The same as for the record."""
