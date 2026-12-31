"""Operators, the forms they have, and what they send. A record is never changed or deleted here."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKey, ForeignKeyConstraint, Index, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, deferred, mapped_column

from core.models import (
    ChangingRow,
    Moment,
    Row,
    by_person,
    in_a_project,
    needed,
    optional,
    own_id,
)


def _form(table: str) -> ForeignKeyConstraint:
    """The form and its version together, so that the two always fit."""
    return ForeignKeyConstraint(
        ["project_id", "instrument_id", "instrument_version_id"],
        [f"instrument_versions.{name}" for name in ("project_id", "instrument_id", "id")],
        name=f"fk_{table}_instrument_version_id",
        ondelete="CASCADE",
    )


class Operator(ChangingRow):
    __tablename__ = "enumerators"
    __table_args__ = (
        own_id("enumerators"),
        Index("uq_enumerators_1", "user_id", unique=True),
    )

    project_id: Mapped[UUID] = in_a_project()
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    """An account of its own for each study, so that no study learns about another."""
    display_name: Mapped[str]
    joined_at: Mapped[datetime | None] = mapped_column(Moment)
    """When the first phone joined."""
    revoked_at: Mapped[datetime | None] = mapped_column(Moment)
    created_by: Mapped[UUID | None] = by_person()


class Assignment(ChangingRow):
    __tablename__ = "form_assignments"
    __table_args__ = (
        own_id("form_assignments"),
        Index("uq_form_assignments_1", "enumerator_id", "instrument_version_id", unique=True),
        Index(
            "uq_form_assignments_p1",
            *("enumerator_id", "instrument_id"),
            unique=True,
            postgresql_where=text("ended_at is null"),
        ),
        needed("form_assignments", "enumerator_id", "enumerators"),
        _form("form_assignments"),
    )

    project_id: Mapped[UUID] = in_a_project()
    enumerator_id: Mapped[UUID]
    instrument_id: Mapped[UUID]
    instrument_version_id: Mapped[UUID]
    target_count: Mapped[int | None]
    ended_at: Mapped[datetime | None] = mapped_column(Moment)
    """Taken back or replaced. Records that were made with it are still accepted."""
    created_by: Mapped[UUID | None] = by_person()


class Record(Row):
    """Only `state` can still be written."""

    __tablename__ = "submissions"
    __table_args__ = (
        own_id("submissions"),
        Index(
            "uq_submissions_p1",
            *("copy_of", "sent_sha256"),
            unique=True,
            postgresql_where=text("copy_of is not null"),
        ),
        Index("ix_submissions_device_id", "device_id"),
        Index("ix_submissions_q1", "project_id", "created_at", "id"),
        Index("ix_submissions_q2", "project_id", "instrument_id", "created_at", "id"),
        Index("ix_submissions_q3", "project_id", "enumerator_id", "created_at", "id"),
        Index("ix_submissions_q4", "project_id", "state", "created_at", "id"),
        Index(
            "ix_submissions_p2",
            *("project_id", "instrument_id", "record_number"),
            postgresql_where=text("record_number is not null"),
        ),
        needed("submissions", "enumerator_id", "enumerators"),
        needed("submissions", "copy_of", "submissions"),
        _form("submissions"),
    )

    project_id: Mapped[UUID] = in_a_project()
    copy_of: Mapped[UUID | None]
    """Another copy came first with the same ID and other content. This is the ID of that one."""
    instrument_id: Mapped[UUID]
    instrument_version_id: Mapped[UUID]
    enumerator_id: Mapped[UUID]
    device_id: Mapped[UUID] = mapped_column(ForeignKey("devices.id"))
    record_number: Mapped[str | None]
    """The study number of a patient file. Two records may have the same one."""
    answers: Mapped[dict[str, Any]] = mapped_column(JSONB)
    consent_given: Mapped[bool | None]
    validation_flags: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    sent_sha256: Mapped[bytes]
    sent_text_enc: Mapped[bytes | None] = deferred(mapped_column())
    """The whole text as the phone sent it, only if `answers` and the identifying ones do not hold
    all of it."""
    sent_after_revocation: Mapped[bool] = mapped_column(server_default=text("false"))
    app_version: Mapped[str | None]
    started_at: Mapped[datetime | None] = mapped_column(Moment)
    completed_at: Mapped[datetime | None] = mapped_column(Moment)
    """By the clock of the phone, which may be wrong. created_at is when it reached BRAINS."""
    state: Mapped[str] = mapped_column(server_default="new")
    created_by: Mapped[UUID | None] = by_person()


class Identifier(Row):
    __tablename__ = "submission_identifiers"
    __table_args__ = (
        own_id("submission_identifiers"),
        Index("uq_submission_identifiers_1", "submission_id", "question_id", unique=True),
        Index("ix_submission_identifiers_question_id", "question_id"),
        needed("submission_identifiers", "submission_id", "submissions"),
        needed("submission_identifiers", "question_id", "instrument_questions"),
    )

    project_id: Mapped[UUID] = in_a_project()
    submission_id: Mapped[UUID]
    question_id: Mapped[UUID]
    value_enc: Mapped[bytes]
    """Begins with the version of its key."""
    created_by: Mapped[UUID | None] = by_person()


class Media(ChangingRow):
    __tablename__ = "submission_media"
    __table_args__ = (
        own_id("submission_media"),
        Index("uq_submission_media_1", "submission_id", "question_id", "sha256", unique=True),
        Index("ix_submission_media_question_id", "question_id"),
        Index("ix_submission_media_file_id", "file_id"),
        needed("submission_media", "submission_id", "submissions"),
        needed("submission_media", "question_id", "instrument_questions"),
        optional("submission_media", "file_id", "files"),
    )

    project_id: Mapped[UUID] = in_a_project()
    submission_id: Mapped[UUID]
    question_id: Mapped[UUID]
    sha256: Mapped[bytes]
    file_id: Mapped[UUID | None]
    """The newest try to send it. It has arrived once that file is clean."""
    created_by: Mapped[UUID | None] = by_person()


class SyncEvent(Row):
    """What came of a record that was sent. IDs and reasons only, never content."""

    __tablename__ = "submission_sync_events"
    __table_args__ = (
        own_id("submission_sync_events"),
        Index(
            "uq_submission_sync_events_1",
            *("enumerator_id", "submission_id", "outcome", "sent_sha256"),
            unique=True,
            postgresql_nulls_not_distinct=True,
        ),
        Index("ix_submission_sync_events_device_id", "device_id"),
        Index("ix_submission_sync_events_q1", "enumerator_id", "created_at"),
        needed("submission_sync_events", "enumerator_id", "enumerators"),
    )

    project_id: Mapped[UUID] = in_a_project()
    submission_id: Mapped[UUID | None]
    enumerator_id: Mapped[UUID]
    device_id: Mapped[UUID] = mapped_column(ForeignKey("devices.id"))
    outcome: Mapped[str]
    reason: Mapped[str | None]
    sent_sha256: Mapped[bytes | None]
    sent_bytes: Mapped[int]
    created_by: Mapped[UUID | None] = by_person()


class Review(Row):
    __tablename__ = "submission_reviews"
    __table_args__ = (
        own_id("submission_reviews"),
        Index("ix_submission_reviews_q1", "submission_id", "id"),
        needed("submission_reviews", "submission_id", "submissions"),
    )

    project_id: Mapped[UUID] = in_a_project()
    submission_id: Mapped[UUID]
    decision: Mapped[str]
    reason: Mapped[str]
    created_by: Mapped[UUID | None] = by_person()
