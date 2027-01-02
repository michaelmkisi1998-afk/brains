"""Forms, their versions, and the sections and questions of each version."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import ARRAY, ForeignKey, ForeignKeyConstraint, Index, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from core.models import ChangingRow, Moment, by_person, in_a_project, needed, own_id

Maybe = JSONB(none_as_null=True)


def _same_version(table: str, column: str, other: str) -> ForeignKeyConstraint:
    """A link that cannot leave the version, so that no published part can pass as a draft's."""
    return ForeignKeyConstraint(
        ["project_id", "version_id", column],
        [f"{other}.project_id", f"{other}.version_id", f"{other}.id"],
        name=f"fk_{table}_{column}",
        ondelete="CASCADE",
    )


class Instrument(ChangingRow):
    __tablename__ = "research_instruments"
    __table_args__ = (own_id("research_instruments"),)

    project_id: Mapped[UUID] = in_a_project()
    kind: Mapped[str]
    title: Mapped[str]
    archived_at: Mapped[datetime | None] = mapped_column(Moment)
    created_by: Mapped[UUID | None] = by_person()


class FormVersion(ChangingRow):
    """Once published, only `retired_at` can still be written."""

    __tablename__ = "instrument_versions"
    __table_args__ = (
        own_id("instrument_versions"),
        Index("uq_instrument_versions_1", "instrument_id", "number", unique=True),
        Index("uq_instrument_versions_2", "project_id", "instrument_id", "id", unique=True),
        Index(
            "uq_instrument_versions_p1",
            "instrument_id",
            unique=True,
            postgresql_where=text("status = 'draft'"),
        ),
        needed("instrument_versions", "instrument_id", "research_instruments"),
    )

    project_id: Mapped[UUID] = in_a_project()
    instrument_id: Mapped[UUID]
    number: Mapped[int]
    status: Mapped[str] = mapped_column(server_default="draft")
    languages: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{en}")
    requires_consent: Mapped[bool] = mapped_column(server_default=text("false"))
    consent_text: Mapped[dict[str, str] | None] = mapped_column(Maybe)
    gps_enabled: Mapped[bool] = mapped_column(server_default=text("false"))
    definition_sha256: Mapped[bytes | None]
    published_at: Mapped[datetime | None] = mapped_column(Moment)
    published_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    retired_at: Mapped[datetime | None] = mapped_column(Moment)
    created_by: Mapped[UUID | None] = by_person()


class FormSection(ChangingRow):
    __tablename__ = "instrument_sections"
    __table_args__ = (
        own_id("instrument_sections"),
        Index("uq_instrument_sections_1", "version_id", "position", unique=True),
        Index("uq_instrument_sections_2", "project_id", "version_id", "id", unique=True),
        needed("instrument_sections", "version_id", "instrument_versions"),
    )

    project_id: Mapped[UUID] = in_a_project()
    version_id: Mapped[UUID]
    title: Mapped[dict[str, str]] = mapped_column(JSONB)
    position: Mapped[int]
    relevance: Mapped[Any | None] = mapped_column(Maybe)
    created_by: Mapped[UUID | None] = by_person()


class FormQuestion(ChangingRow):
    __tablename__ = "instrument_questions"
    __table_args__ = (
        own_id("instrument_questions"),
        Index("uq_instrument_questions_1", "version_id", "question_key", unique=True),
        Index("uq_instrument_questions_2", "project_id", "version_id", "id", unique=True),
        Index("ix_instrument_questions_repeat_group_id", "repeat_group_id"),
        Index("ix_instrument_questions_q1", "section_id", "position"),
        _same_version("instrument_questions", "section_id", "instrument_sections"),
        _same_version("instrument_questions", "repeat_group_id", "instrument_questions"),
    )

    project_id: Mapped[UUID] = in_a_project()
    version_id: Mapped[UUID]
    section_id: Mapped[UUID]
    repeat_group_id: Mapped[UUID | None]
    question_key: Mapped[str]
    question_type: Mapped[str]
    label: Mapped[dict[str, str]] = mapped_column(JSONB)
    hint: Mapped[dict[str, str] | None] = mapped_column(Maybe)
    position: Mapped[int]
    is_required: Mapped[bool] = mapped_column(server_default=text("false"))
    constraints: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    relevance: Mapped[Any | None] = mapped_column(Maybe)
    calculation: Mapped[Any | None] = mapped_column(Maybe)
    """JSON null, not nothing, while a calculated question in a draft has no calculation yet."""
    is_identifier: Mapped[bool] = mapped_column(server_default=text("false"))
    created_by: Mapped[UUID | None] = by_person()


class ChoiceOption(ChangingRow):
    __tablename__ = "choice_options"
    __table_args__ = (
        own_id("choice_options"),
        Index("uq_choice_options_1", "question_id", "value", unique=True),
        Index("ix_choice_options_version_id", "version_id"),
        _same_version("choice_options", "question_id", "instrument_questions"),
    )

    project_id: Mapped[UUID] = in_a_project()
    version_id: Mapped[UUID]
    question_id: Mapped[UUID]
    value: Mapped[str]
    label: Mapped[dict[str, str]] = mapped_column(JSONB)
    position: Mapped[int]
    created_by: Mapped[UUID | None] = by_person()


class QuestionComponent(ChangingRow):
    """The part of the study that a question serves."""

    __tablename__ = "question_components"
    __table_args__ = (
        own_id("question_components"),
        Index("uq_question_components_1", "question_id", "component_id", unique=True),
        Index("ix_question_components_version_id", "version_id"),
        Index("ix_question_components_component_id", "component_id"),
        _same_version("question_components", "question_id", "instrument_questions"),
        needed("question_components", "component_id", "research_components"),
    )

    project_id: Mapped[UUID] = in_a_project()
    version_id: Mapped[UUID]
    """The same version as the question's. Kept here so that the lock is found at once."""
    question_id: Mapped[UUID]
    component_id: Mapped[UUID]
    created_by: Mapped[UUID | None] = by_person()
