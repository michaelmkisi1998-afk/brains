from decimal import Decimal
from uuid import UUID

from sqlalchemy import ForeignKey, Index, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from core.models import Row, by_person, in_a_project, needed, optional, own_id


class Score(Row):
    """A practice score. Never a university mark."""

    __tablename__ = "mock_exam_scores"
    __table_args__ = (
        own_id("mock_exam_scores"),
        Index("ix_mock_exam_scores_document_version_id", "document_version_id"),
        Index("ix_mock_exam_scores_rule_pack_id", "rule_pack_id"),
        needed("mock_exam_scores", "document_version_id", "document_versions"),
    )

    project_id: Mapped[UUID] = in_a_project()
    document_version_id: Mapped[UUID]
    rule_pack_id: Mapped[UUID] = mapped_column(ForeignKey("rule_packs.id"))
    marks_available: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    marks_awarded: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    scaled_score: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    created_by: Mapped[UUID | None] = by_person()


class Part(Row):
    __tablename__ = "mock_exam_parts"
    __table_args__ = (
        own_id("mock_exam_parts"),
        Index("uq_mock_exam_parts_1", "score_id", "part_key", unique=True),
        needed("mock_exam_parts", "score_id", "mock_exam_scores"),
    )

    project_id: Mapped[UUID] = in_a_project()
    score_id: Mapped[UUID]
    part_key: Mapped[str]
    marks_available: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    marks_awarded: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    created_by: Mapped[UUID | None] = by_person()


class Loss(Row):
    __tablename__ = "mock_exam_losses"
    __table_args__ = (
        own_id("mock_exam_losses"),
        Index("ix_mock_exam_losses_part_id", "part_id"),
        Index("ix_mock_exam_losses_issue_id", "issue_id"),
        needed("mock_exam_losses", "part_id", "mock_exam_parts"),
        optional("mock_exam_losses", "issue_id", "research_issues"),
    )

    project_id: Mapped[UUID] = in_a_project()
    part_id: Mapped[UUID]
    marks_lost: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    reason: Mapped[str]
    page: Mapped[int | None]
    location: Mapped[str]
    issue_id: Mapped[UUID | None]
    created_by: Mapped[UUID | None] = by_person()
