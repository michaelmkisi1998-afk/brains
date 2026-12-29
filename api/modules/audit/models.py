from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKey, Index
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


class Audit(ChangingRow):
    """One check of a saved version."""

    __tablename__ = "research_audits"
    __table_args__ = (
        own_id("research_audits"),
        Index("ix_research_audits_document_version_id", "document_version_id"),
        Index("ix_research_audits_job_id", "job_id"),
        needed("research_audits", "document_version_id", "document_versions"),
    )

    project_id: Mapped[UUID] = in_a_project()
    document_version_id: Mapped[UUID]
    job_id: Mapped[UUID | None] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(server_default="queued")
    prompt_version: Mapped[str | None]
    summary: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    """What is done so far, and why it stopped if it did."""
    created_by: Mapped[UUID | None] = by_person()


class Issue(ChangingRow):
    """A weak point: where it is, why it matters and what to do."""

    __tablename__ = "research_issues"
    __table_args__ = (
        own_id("research_issues"),
        Index("uq_research_issues_1", "project_id", "number", unique=True),
        Index("ix_research_issues_audit_id", "audit_id"),
        Index("ix_research_issues_section_id", "section_id"),
        Index("ix_research_issues_section_version_id", "section_version_id"),
        Index("ix_research_issues_q1", "project_id", "status", "severity"),
        optional("research_issues", "audit_id", "research_audits"),
        optional("research_issues", "section_id", "document_sections"),
        optional("research_issues", "section_version_id", "section_versions"),
    )

    project_id: Mapped[UUID] = in_a_project()
    audit_id: Mapped[UUID | None]
    number: Mapped[int]
    category: Mapped[str]
    severity: Mapped[str]
    certainty: Mapped[str]
    title: Mapped[str]
    explanation: Mapped[str]
    why_it_matters: Mapped[str]
    recommendation: Mapped[str]
    suggested_text: Mapped[str | None]
    section_id: Mapped[UUID | None]
    section_version_id: Mapped[UUID | None]
    page: Mapped[int | None]
    paragraph: Mapped[int | None]
    status: Mapped[str] = mapped_column(server_default="open")
    recheck: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    """After a solution was applied: whether the weak point is gone, and why."""
    resolved_by: Mapped[UUID | None] = by_person()
    resolved_at: Mapped[datetime | None] = mapped_column(Moment)
    created_by: Mapped[UUID | None] = by_person()


class IssueComponent(Row):
    __tablename__ = "issue_components"
    __table_args__ = (
        own_id("issue_components"),
        Index("uq_issue_components_1", "issue_id", "component_id", unique=True),
        Index("ix_issue_components_component_id", "component_id"),
        needed("issue_components", "issue_id", "research_issues"),
        needed("issue_components", "component_id", "research_components"),
    )

    project_id: Mapped[UUID] = in_a_project()
    issue_id: Mapped[UUID]
    component_id: Mapped[UUID]
    created_by: Mapped[UUID | None] = by_person()
