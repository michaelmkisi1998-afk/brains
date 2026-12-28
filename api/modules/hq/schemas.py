from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints

from core.account_schemas import Code

Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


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


class LoginRecords(BaseModel):
    items: list[LoginRecord]
    next: UUID | None


class PersonLine(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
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
    details: dict[str, Any]
    reason: str | None


class Logbook(BaseModel):
    items: list[ActionShown]
    next: UUID | None
