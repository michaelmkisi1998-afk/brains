"""Tables for accounts, sign-in, jobs and records of activity."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    DateTime,
    FetchedValue,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    SmallInteger,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from core.database import Base, new_id

Moment = DateTime(timezone=True)


class Row(Base):
    __abstract__ = True

    id: Mapped[UUID] = mapped_column(primary_key=True, default=new_id)
    created_at: Mapped[datetime] = mapped_column(Moment, server_default=func.now())


class ChangingRow(Row):
    __abstract__ = True

    # The database sets both, so they are read back after every change.
    updated_at: Mapped[datetime] = mapped_column(
        Moment, server_default=func.now(), server_onupdate=FetchedValue()
    )
    row_version: Mapped[int] = mapped_column(
        server_default=text("1"), server_onupdate=FetchedValue()
    )


def inside(table: str, column: str, other: str, **how: Any) -> ForeignKeyConstraint:
    """A link that cannot leave the project."""
    return ForeignKeyConstraint(
        ["project_id", column],
        [f"{other}.project_id", f"{other}.id"],
        name=f"fk_{table}_{column}",
        **how,
    )


def needed(table: str, column: str, other: str) -> ForeignKeyConstraint:
    return inside(table, column, other, ondelete="CASCADE")


def optional(table: str, column: str, other: str, **how: Any) -> ForeignKeyConstraint:
    """Checked at the very end, because deleting a project may delete the other row first."""
    return inside(table, column, other, deferrable=True, initially="DEFERRED", **how)


def in_a_project() -> Mapped[UUID]:
    return mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))


def by_person() -> Mapped[UUID | None]:
    return mapped_column(ForeignKey("users.id"))


def own_id(table: str) -> Index:
    """What a link from inside the same project points at."""
    return Index(f"uq_{table}_project_id_id", "project_id", "id", unique=True)


class User(ChangingRow):
    __tablename__ = "users"
    __table_args__ = (
        Index("uq_users_p1", "email", unique=True, postgresql_where=text("email is not null")),
        Index("uq_users_p2", "is_owner", unique=True, postgresql_where=text("is_owner")),
    )

    kind: Mapped[str] = mapped_column(server_default="person")
    """An "operator" collects data for one study, and has no email and no password."""
    email: Mapped[str | None]
    password_hash: Mapped[str | None]
    full_name: Mapped[str | None]
    locale: Mapped[str] = mapped_column(server_default="en")
    status: Mapped[str] = mapped_column(server_default="active")
    is_admin: Mapped[bool] = mapped_column(server_default=text("false"))
    is_owner: Mapped[bool] = mapped_column(server_default=text("false"))
    email_verified_at: Mapped[datetime | None] = mapped_column(Moment)
    totp_secret_enc: Mapped[bytes | None]
    totp_on_at: Mapped[datetime | None] = mapped_column(Moment)
    totp_last_step: Mapped[int | None]
    """The time step of the last code used, so that no code works twice."""
    banned_at: Mapped[datetime | None] = mapped_column(Moment)
    banned_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    ban_reason: Mapped[str | None]
    ban_reason_shown: Mapped[bool] = mapped_column(server_default=text("false"))
    removed_at: Mapped[datetime | None] = mapped_column(Moment)
    removed_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))


class Device(ChangingRow):
    """A phone that joined with a code. It belongs to one operator."""

    __tablename__ = "devices"
    __table_args__ = (Index("ix_devices_user_id", "user_id"),)

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    platform: Mapped[str]
    app_version: Mapped[str | None]
    last_seen_at: Mapped[datetime] = mapped_column(Moment, server_default=func.now())
    revoked_at: Mapped[datetime | None] = mapped_column(Moment)


class SignIn(ChangingRow):
    __tablename__ = "sessions"
    __table_args__ = (
        Index("uq_sessions_token_hash", "token_hash", unique=True),
        Index("ix_sessions_user_id", "user_id"),
        Index("ix_sessions_device_id", "device_id"),
        Index("ix_sessions_q1", "expires_at"),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    device_id: Mapped[UUID | None] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    """Only for a phone. It opens /sync and nothing else, and nothing else opens /sync."""
    token_hash: Mapped[bytes]
    expires_at: Mapped[datetime] = mapped_column(Moment)
    revoked_at: Mapped[datetime | None] = mapped_column(Moment)
    two_step_at: Mapped[datetime | None] = mapped_column(Moment)
    last_seen_at: Mapped[datetime] = mapped_column(Moment, server_default=func.now())


class OneTimeToken(ChangingRow):
    __tablename__ = "one_time_tokens"
    __table_args__ = (
        Index("uq_one_time_tokens_token_hash", "token_hash", unique=True),
        Index("ix_one_time_tokens_user_id", "user_id", "created_at"),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    purpose: Mapped[str]
    token_hash: Mapped[bytes]
    expires_at: Mapped[datetime] = mapped_column(Moment)
    used_at: Mapped[datetime | None] = mapped_column(Moment)


class LoginEvent(Row):
    """One try to sign in or enter a two-step code, right or wrong. Never the password."""

    __tablename__ = "login_events"
    __table_args__ = (
        Index("ix_login_events_q1", "typed_email", "created_at"),
        Index("ix_login_events_q2", "address", "created_at"),
        Index("ix_login_events_q3", "user_id", "created_at"),
        Index("ix_login_events_q4", "created_at", "id"),
    )

    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    typed_email: Mapped[str | None]
    result: Mapped[str]
    address: Mapped[str | None]
    user_agent: Mapped[str | None]
    request_id: Mapped[UUID | None]
    device_hash: Mapped[bytes | None]


class BlockedDevice(Row):
    """A browser that a banned person used. No new account can be made there."""

    __tablename__ = "blocked_devices"
    __table_args__ = (
        Index("uq_blocked_devices_1", "user_id", "device_hash", unique=True),
        Index("ix_blocked_devices_q1", "device_hash"),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    device_hash: Mapped[bytes]


class AdminReason(Row):
    """Why an admin did something. Has the ID of its audit event."""

    __tablename__ = "admin_reasons"
    __table_args__ = (Index("ix_admin_reasons_user_id", "user_id"),)

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    reason: Mapped[str]


class File(ChangingRow):
    """Describes a stored file. The bytes are in the file store, never here."""

    __tablename__ = "files"
    __table_args__ = (
        Index("uq_files_project_id_id", "project_id", "id", unique=True),
        Index("uq_files_storage_key", "storage_key", unique=True),
        Index(
            "ix_files_p1",
            "project_id",
            "created_by",
            postgresql_where=text("kind = 'field' and status in ('waiting','scanning')"),
        ),
        Index(
            "uq_files_p1",
            "project_id",
            "kind",
            "sha256",
            unique=True,
            postgresql_where=text(
                "status in ('waiting','scanning','clean') and kind not in ('field','export')"
            ),
        ),
    )

    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    kind: Mapped[str]
    storage_key: Mapped[str]
    original_name: Mapped[str | None]
    """Only a label. It is never used as a key, a path or part of a command."""
    media_type: Mapped[str]
    size: Mapped[int] = mapped_column("bytes", BigInteger)
    sha256: Mapped[bytes]
    """What the browser promised, until the status is clean. From then on, what we measured."""
    sensitivity: Mapped[str] = mapped_column(server_default="project")
    status: Mapped[str] = mapped_column(server_default="waiting")
    reject_reason: Mapped[str | None]
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))


class Job(ChangingRow):
    __tablename__ = "jobs"
    __table_args__ = (
        Index("ix_jobs_q1", "project_id", "created_at"),
        Index("ix_jobs_p1", "created_at", postgresql_where=text("status in ('queued','running')")),
        Index(
            "uq_jobs_p1",
            "dedupe_key",
            unique=True,
            postgresql_where=text("dedupe_key is not null and status in ('queued','running')"),
        ),
    )

    project_id: Mapped[UUID | None] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str]
    queue: Mapped[str]
    status: Mapped[str] = mapped_column(server_default="queued")
    dedupe_key: Mapped[str | None]
    input: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    progress: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    attempts: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    max_attempts: Mapped[int] = mapped_column(SmallInteger, server_default=text("3"))
    not_before: Mapped[datetime | None] = mapped_column(Moment)
    heartbeat_at: Mapped[datetime | None] = mapped_column(Moment)
    started_at: Mapped[datetime | None] = mapped_column(Moment)
    finished_at: Mapped[datetime | None] = mapped_column(Moment)
    error_type: Mapped[str | None]
    error_detail: Mapped[str | None]


class RememberedRequest(Row):
    """A creating request that was already carried out. Holds the new ID, never content."""

    __tablename__ = "idempotency_keys"
    __table_args__ = (
        Index("uq_idempotency_keys_1", "user_id", "route", "key", unique=True),
        Index("ix_idempotency_keys_q1", "expires_at"),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    route: Mapped[str]
    key: Mapped[str]
    request_sha256: Mapped[bytes]
    made_id: Mapped[UUID]
    expires_at: Mapped[datetime] = mapped_column(Moment)


class AuditEvent(Row):
    """Proof of who did what. Holds IDs, never content."""

    __tablename__ = "audit_events"
    __table_args__ = (
        Index("ix_audit_events_q1", "project_id", "created_at"),
        Index("ix_audit_events_q2", "actor_user_id", "created_at"),
        Index(
            "ix_audit_events_q3",
            "created_at",
            "id",
            postgresql_where=text("actor_kind = 'admin'"),
        ),
    )

    project_id: Mapped[UUID | None]
    actor_user_id: Mapped[UUID | None]
    actor_kind: Mapped[str]
    action: Mapped[str]
    target_kind: Mapped[str | None]
    target_id: Mapped[UUID | None]
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    request_id: Mapped[UUID | None]


class ErrorEvent(Row):
    __tablename__ = "error_events"
    __table_args__ = (
        Index("ix_error_events_q1", "created_at"),
        Index("ix_error_events_q2", "fingerprint", "created_at"),
    )

    request_id: Mapped[UUID | None]
    source: Mapped[str]
    error_type: Mapped[str]
    message: Mapped[str]
    fingerprint: Mapped[str]


class AppSetting(ChangingRow):
    """A switch for the whole app, changed in HQ."""

    __tablename__ = "app_settings"
    __table_args__ = (Index("uq_app_settings_name", "name", unique=True),)

    name: Mapped[str]
    value: Mapped[Any] = mapped_column(JSONB)
    changed_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))


class Invitation(Row):
    __tablename__ = "invitations"
    __table_args__ = (Index("uq_invitations_email", "email", unique=True),)

    email: Mapped[str]
    invited_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))


class Tip(ChangingRow):
    """One plain sentence that passes at sign-in and on loading screens."""

    __tablename__ = "tips"
    __table_args__ = (Index("ix_tips_q1", "position", "id"),)

    text_en: Mapped[str]
    text_sw: Mapped[str | None]
    position: Mapped[int]
    is_on: Mapped[bool] = mapped_column(server_default=text("true"))


class Announcement(Row):
    """A message from HQ to everyone, until it is ended."""

    __tablename__ = "announcements"
    __table_args__ = (
        Index("ix_announcements_p1", "created_at", postgresql_where=text("ended_at is null")),
    )

    text: Mapped[str]
    made_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    ended_at: Mapped[datetime | None] = mapped_column(Moment)


class SupportRequest(ChangingRow):
    __tablename__ = "support_requests"
    __table_args__ = (
        Index("ix_support_requests_q1", "user_id", "created_at"),
        Index("ix_support_requests_p1", "created_at", postgresql_where=text("status = 'open'")),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    message: Mapped[str]
    answer: Mapped[str | None]
    status: Mapped[str] = mapped_column(server_default="open")


class RecoveryCode(Row):
    __tablename__ = "recovery_codes"
    __table_args__ = (Index("uq_recovery_codes_1", "user_id", "code_hash", unique=True),)

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    code_hash: Mapped[bytes]
    used_at: Mapped[datetime | None] = mapped_column(Moment)


class StaleMark(ChangingRow):
    """Something this was made from has changed, so the researcher should look at it again."""

    __tablename__ = "stale_marks"
    __table_args__ = (
        own_id("stale_marks"),
        Index(
            "uq_stale_marks_p1",
            *("project_id", "target_kind", "target_id", "cause_kind", "cause_id"),
            unique=True,
            postgresql_where=text("cleared_at is null"),
        ),
    )

    project_id: Mapped[UUID] = in_a_project()
    target_kind: Mapped[str]
    target_id: Mapped[UUID]
    cause_kind: Mapped[str]
    cause_id: Mapped[UUID]
    cleared_at: Mapped[datetime | None] = mapped_column(Moment)
    created_by: Mapped[UUID | None] = by_person()
