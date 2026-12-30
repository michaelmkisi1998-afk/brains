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
    inside,
    optional,
)


class Document(ChangingRow):
    __tablename__ = "documents"
    __table_args__ = (
        Index("uq_documents_project_id_id", "project_id", "id", unique=True),
        Index(
            "uq_documents_p1",
            "project_id",
            "source_file_id",
            unique=True,
            postgresql_where=text("source_file_id is not null"),
        ),
        inside("documents", "source_file_id", "files", deferrable=True, initially="DEFERRED"),
    )

    project_id: Mapped[UUID] = in_a_project()
    kind: Mapped[str]
    origin: Mapped[str]
    title: Mapped[str]
    source_file_id: Mapped[UUID | None]
    parse_status: Mapped[str] = mapped_column(server_default="not_needed")
    parse_error: Mapped[str | None]
    parse_warnings: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    """What the file had and this does not: {"lost": {"comment": 14}, "notes": [...]}"""
    pages: Mapped[int | None]
    used_ocr: Mapped[bool] = mapped_column(server_default=text("false"))
    confirmed_at: Mapped[datetime | None] = mapped_column(Moment)
    created_by: Mapped[UUID | None] = by_person()


class Section(ChangingRow):
    __tablename__ = "document_sections"
    __table_args__ = (
        Index("uq_document_sections_project_id_id", "project_id", "id", unique=True),
        Index("ix_document_sections_q1", "project_id", "document_id", "position"),
        inside("document_sections", "document_id", "documents", ondelete="CASCADE"),
        inside(
            "document_sections",
            "current_version_id",
            "section_versions",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
    )

    project_id: Mapped[UUID] = in_a_project()
    document_id: Mapped[UUID]
    heading: Mapped[str]
    """Empty for the text before the first heading, such as a title page."""
    level: Mapped[int] = mapped_column(SmallInteger)
    part: Mapped[str]
    position: Mapped[int]
    draft_content: Mapped[list[Any]] = mapped_column(JSONB, server_default="[]")
    draft_text: Mapped[str] = mapped_column(server_default="")
    current_version_id: Mapped[UUID | None]
    source_page: Mapped[int | None]
    unsure: Mapped[bool] = mapped_column(server_default=text("false"))
    removed_at: Mapped[datetime | None] = mapped_column(Moment)
    created_by: Mapped[UUID | None] = by_person()


class SectionVersion(Row):
    __tablename__ = "section_versions"
    __table_args__ = (
        Index("uq_section_versions_project_id_id", "project_id", "id", unique=True),
        Index("uq_section_versions_1", "project_id", "section_id", "number", unique=True),
        Index("ix_section_versions_proposal_id", "proposal_id"),
        inside("section_versions", "section_id", "document_sections", ondelete="CASCADE"),
        optional("section_versions", "proposal_id", "solution_proposals", use_alter=True),
    )

    project_id: Mapped[UUID] = in_a_project()
    section_id: Mapped[UUID]
    number: Mapped[int]
    heading: Mapped[str]
    level: Mapped[int] = mapped_column(SmallInteger)
    part: Mapped[str]
    content: Mapped[list[Any]] = mapped_column(JSONB)
    content_text: Mapped[str]
    content_sha256: Mapped[bytes]
    author_kind: Mapped[str]
    proposal_id: Mapped[UUID | None]
    """The solution it came from."""
    created_by: Mapped[UUID | None] = by_person()


class DocumentVersion(Row):
    __tablename__ = "document_versions"
    __table_args__ = (
        Index("uq_document_versions_project_id_id", "project_id", "id", unique=True),
        Index("uq_document_versions_1", "project_id", "document_id", "number", unique=True),
        Index("ix_document_versions_proposal_id", "proposal_id"),
        inside("document_versions", "document_id", "documents", ondelete="CASCADE"),
        optional("document_versions", "proposal_id", "solution_proposals", use_alter=True),
    )

    project_id: Mapped[UUID] = in_a_project()
    document_id: Mapped[UUID]
    number: Mapped[int]
    label: Mapped[str | None]
    proposal_id: Mapped[UUID | None]
    created_by: Mapped[UUID | None] = by_person()


class DocumentVersionSection(Row):
    __tablename__ = "document_version_sections"
    __table_args__ = (
        Index("uq_document_version_sections_project_id_id", "project_id", "id", unique=True),
        Index(
            "uq_document_version_sections_1",
            "project_id",
            "document_version_id",
            "position",
            unique=True,
        ),
        Index("ix_document_version_sections_q1", "project_id", "section_version_id"),
        inside(
            "document_version_sections",
            "document_version_id",
            "document_versions",
            ondelete="CASCADE",
        ),
        inside(
            "document_version_sections",
            "section_version_id",
            "section_versions",
            ondelete="CASCADE",
        ),
    )

    project_id: Mapped[UUID] = in_a_project()
    document_version_id: Mapped[UUID]
    section_version_id: Mapped[UUID]
    position: Mapped[int]
