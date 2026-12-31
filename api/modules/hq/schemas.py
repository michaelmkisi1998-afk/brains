from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from core.account_schemas import Code
from core.bodies import Body

Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class BackupMade(Body):
    """What the backup service saved. A restore is checked against the sum."""

    name: Annotated[str, Field(pattern=r"^db/\d{4}-\d\d-\d\dT\d{6}Z\.dump\.age$")]
    bytes: Annotated[int, Field(gt=0)]
    sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class LoginRecord(BaseModel):
    id: UUID
    created_at: datetime
    user_id: UUID | None
    typed_email: str | None
    full_name: str | None
    """Nothing if no account has this email."""
    result: str
    address: str | None
    user_agent: str | None
    last_seen_at: datetime | None = None
    """Only in the list of who is signed in now."""


class LoginRecords(BaseModel):
    items: list[LoginRecord]
    next: UUID | None


class StudyOf(BaseModel):
    """The study that an operator collects data for."""

    project_id: UUID
    title: str
    researcher_id: UUID | None
    researcher_name: str | None


class PersonLine(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: Literal["person", "operator"]
    """An operator is an account of one study, on phones only: no email, password or sign-in."""
    study: StudyOf | None = None
    """Only of an operator, and only for the owner. An admin cannot look at studies."""
    full_name: str | None
    email: str | None
    status: Literal["active", "banned", "removed", "closed"]
    is_admin: bool
    is_owner: bool
    created_at: datetime
    last_seen_at: datetime | None = None


class PersonLines(BaseModel):
    items: list[PersonLine]
    next: UUID | None


class PersonShown(PersonLine):
    email_verified_at: datetime | None
    two_step_on: bool
    open_sessions: int
    """In browsers. An operator has none."""
    phones: int
    """Of an operator: those that joined and were not cut off by the researcher."""
    banned_at: datetime | None
    ban_reason: str | None
    ban_reason_shown: bool
    removed_at: datetime | None
    gone_at: datetime | None
    """When a removed account is deleted for good. Until then it can be brought back."""


class Ban(Code):
    reason: Reason
    show_reason: bool = False


class Remove(Code):
    full_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
    """Typed again by the admin, so that the wrong person is not removed."""
    reason: Reason


class SetAdmin(Code):
    admin: bool


class ActionShown(BaseModel):
    """One line of the Logbook."""

    id: UUID
    created_at: datetime
    action: str
    actor_id: UUID | None
    actor_name: str | None
    target_id: UUID | None
    target_name: str | None
    person_id: UUID | None = None
    person_name: str | None = None
    """Whose project it was, when a project was looked at."""
    details: dict[str, Any]
    reason: str | None


class Logbook(BaseModel):
    items: list[ActionShown]
    next: UUID | None


# Controls


class SetSwitch(Code):
    value: str | bool


class Invited(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    created_at: datetime


class InvitedList(BaseModel):
    items: list[Invited]


class TipText(Body):
    text_en: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    text_sw: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
        | None
    ) = None
    position: Annotated[int, Field(ge=0, le=10_000)]
    is_on: bool = True


class TipShown(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    text_en: str
    text_sw: str | None
    position: int
    is_on: bool


class TipList(BaseModel):
    items: list[TipShown]


class NewAnnouncement(Code):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class AnnouncementShown(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    text: str
    created_at: datetime
    ended_at: datetime | None


class AnnouncementList(BaseModel):
    items: list[AnnouncementShown]


Long = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]


class AskForHelp(Body):
    message: Long


class Answer(Body):
    answer: Long


class RequestShown(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    full_name: str | None = None
    message: str
    answer: str | None
    status: Literal["open", "closed"]
    created_at: datetime


class RequestList(BaseModel):
    items: list[RequestShown]


class Notices(BaseModel):
    """What everyone may see, also before signing in."""

    new_accounts: Literal["open", "invitation", "closed"]
    maintenance: str
    world: Literal["full", "light", "still"]
    tips: list[TipShown]


class JobShown(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: str
    status: str
    attempts: int
    error_type: str | None
    error_detail: str | None
    created_at: datetime
    not_before: datetime | None
    """Planned for later, so it is not stuck before this time."""
    finished_at: datetime | None


class FaultShown(BaseModel):
    """The same fault, counted. Never what a person typed."""

    source: str
    message: str
    times: int
    last_at: datetime


class Engine(BaseModel):
    waiting: int
    stuck: int
    """Waiting for more than 15 minutes."""
    running: int
    failed_today: int
    jobs: list[JobShown]
    """The newest that failed, wait or run."""
    faults: list[FaultShown]
    storage_bytes: int
    last_backup_at: datetime | None
    """Nothing until backups are set up, when BRAINS goes live."""


class Summary(BaseModel):
    researchers: int
    active_this_week: int
    faults_today: int
    stuck_jobs: int
    open_requests: int
    ai_spent_usd: float
    ai_near_limit: bool
    ai_limit_usd: float


class AiLimit(Code):
    usd: Annotated[float, Field(ge=0, le=100_000)]
    scope: Literal["app", "account"]


class PublishRules(Code):
    draft_id: UUID
