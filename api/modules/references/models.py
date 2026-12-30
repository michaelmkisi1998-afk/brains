from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Index, SmallInteger, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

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


class Reference(ChangingRow):
    """One source in the library. `csl` holds every detail, as `schemas.Details` writes it."""

    __tablename__ = "reference_items"
    __table_args__ = (
        own_id("reference_items"),
        Index("ix_reference_items_file_id", "file_id"),
        Index(
            "uq_reference_items_p1",
            "project_id",
            "doi",
            unique=True,
            postgresql_where=text("doi is not null and removed_at is null"),
        ),
        optional("reference_items", "file_id", "files"),
    )

    project_id: Mapped[UUID] = in_a_project()
    item_type: Mapped[str]
    title: Mapped[str]
    authors: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    year: Mapped[int | None] = mapped_column(SmallInteger)
    container_title: Mapped[str | None]
    doi: Mapped[str | None]
    url: Mapped[str | None]
    csl: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    region: Mapped[str | None]
    verification: Mapped[str] = mapped_column(server_default="unverified")
    access_level: Mapped[str] = mapped_column(server_default="metadata")
    file_id: Mapped[UUID | None]
    removed_at: Mapped[datetime | None] = mapped_column(Moment)
    created_by: Mapped[UUID | None] = by_person()


class ReferenceCheck(Row):
    """What one supplier answered about a source, and when."""

    __tablename__ = "reference_checks"
    __table_args__ = (
        own_id("reference_checks"),
        Index("ix_reference_checks_reference_id", "reference_id"),
        needed("reference_checks", "reference_id", "reference_items"),
    )

    project_id: Mapped[UUID] = in_a_project()
    reference_id: Mapped[UUID]
    provider: Mapped[str]
    query: Mapped[str]
    provider_record_id: Mapped[str | None]
    answer: Mapped[str]
    retrieved_at: Mapped[datetime] = mapped_column(Moment)
    response: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    created_by: Mapped[UUID | None] = by_person()


class ReferenceObjective(ChangingRow):
    __tablename__ = "reference_objectives"
    __table_args__ = (
        own_id("reference_objectives"),
        Index("uq_reference_objectives_1", "reference_id", "objective_id", unique=True),
        Index("ix_reference_objectives_objective_id", "objective_id"),
        needed("reference_objectives", "reference_id", "reference_items"),
        needed("reference_objectives", "objective_id", "research_objectives"),
    )

    project_id: Mapped[UUID] = in_a_project()
    reference_id: Mapped[UUID]
    objective_id: Mapped[UUID]
    created_by: Mapped[UUID | None] = by_person()


class Passage(Row):
    """The exact words of a source, and where they stand in it."""

    __tablename__ = "source_passages"
    __table_args__ = (
        own_id("source_passages"),
        Index("ix_source_passages_reference_id", "reference_id"),
        needed("source_passages", "reference_id", "reference_items"),
    )

    project_id: Mapped[UUID] = in_a_project()
    reference_id: Mapped[UUID]
    passage: Mapped[str]
    page: Mapped[str | None]
    read_from: Mapped[str]
    created_by: Mapped[UUID | None] = by_person()


class Citation(Row):
    """A place in one saved version of the text that cites a source."""

    __tablename__ = "citations"
    __table_args__ = (
        own_id("citations"),
        Index("uq_citations_1", "section_version_id", "node_id", "reference_id", unique=True),
        Index("ix_citations_reference_id", "reference_id"),
        needed("citations", "section_version_id", "section_versions"),
        needed("citations", "reference_id", "reference_items"),
    )

    project_id: Mapped[UUID] = in_a_project()
    section_version_id: Mapped[UUID]
    node_id: Mapped[str]
    reference_id: Mapped[UUID]
    locator: Mapped[str | None]
    created_by: Mapped[UUID | None] = by_person()


class ClaimCheck(Row):
    """Whether the source says what the text says that it does."""

    __tablename__ = "claim_checks"
    __table_args__ = (
        own_id("claim_checks"),
        Index("ix_claim_checks_citation_id", "citation_id"),
        Index("ix_claim_checks_passage_id", "passage_id"),
        Index("ix_claim_checks_file_id", "file_id"),
        needed("claim_checks", "citation_id", "citations"),
        optional("claim_checks", "passage_id", "source_passages"),
        optional("claim_checks", "file_id", "files"),
    )

    project_id: Mapped[UUID] = in_a_project()
    citation_id: Mapped[UUID]
    claim_text: Mapped[str]
    passage_id: Mapped[UUID | None]
    file_id: Mapped[UUID | None]
    """The PDF that was opened for it. The same one is never paid for twice."""
    verdict: Mapped[str]
    explanation: Mapped[str | None]
    created_by: Mapped[UUID | None] = by_person()
