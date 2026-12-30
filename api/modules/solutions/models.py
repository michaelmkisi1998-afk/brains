from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKey, Index, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from core.models import ChangingRow, Moment, by_person, in_a_project, needed, optional, own_id


class Proposal(ChangingRow):
    """One prepared solution, waiting for the researcher's decision. A decision is final."""

    __tablename__ = "solution_proposals"
    __table_args__ = (
        own_id("solution_proposals"),
        Index("ix_solution_proposals_job_id", "job_id"),
        Index("ix_solution_proposals_issue_id", "issue_id"),
        Index("ix_solution_proposals_feedback_item_id", "feedback_item_id"),
        Index("ix_solution_proposals_undoes_proposal_id", "undoes_proposal_id"),
        Index("ix_solution_proposals_q1", "project_id", "status", text("created_at desc")),
        Index(
            "uq_solution_proposals_p1",
            "undoes_proposal_id",
            unique=True,
            postgresql_where=text("status = 'applied'"),
        ),
        optional("solution_proposals", "issue_id", "research_issues"),
        optional("solution_proposals", "feedback_item_id", "feedback_items"),
        optional("solution_proposals", "undoes_proposal_id", "solution_proposals"),
    )

    project_id: Mapped[UUID] = in_a_project()
    kind: Mapped[str]
    origin: Mapped[str]
    status: Mapped[str] = mapped_column(server_default="preparing")
    job_id: Mapped[UUID | None] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"))
    issue_id: Mapped[UUID | None]
    feedback_item_id: Mapped[UUID | None]
    problem: Mapped[str]
    asked: Mapped[str | None]
    """What the researcher wants it to keep in mind."""
    solution: Mapped[str | None]
    rationale: Mapped[str | None]
    remaining_weakness: Mapped[str | None]
    alternatives: Mapped[list[Any]] = mapped_column(JSONB, server_default="[]")
    decided_by: Mapped[UUID | None] = by_person()
    decided_at: Mapped[datetime | None] = mapped_column(Moment)
    reject_reason: Mapped[str | None]
    undoes_proposal_id: Mapped[UUID | None]
    created_by: Mapped[UUID | None] = by_person()


class Change(ChangingRow):
    __tablename__ = "proposal_changes"
    __table_args__ = (
        own_id("proposal_changes"),
        Index("uq_proposal_changes_1", "proposal_id", "position", unique=True),
        Index(
            "uq_proposal_changes_2",
            *("proposal_id", "target_kind", "target_id", "operation"),
            unique=True,
        ),
        needed("proposal_changes", "proposal_id", "solution_proposals"),
    )

    project_id: Mapped[UUID] = in_a_project()
    proposal_id: Mapped[UUID]
    position: Mapped[int]
    operation: Mapped[str]
    target_kind: Mapped[str]
    target_id: Mapped[UUID]
    base_version: Mapped[int]
    before: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    after: Mapped[dict[str, Any]] = mapped_column(JSONB)
    edited_after: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    """The researcher's own wording, kept beside the first one."""
    created_by: Mapped[UUID | None] = by_person()
