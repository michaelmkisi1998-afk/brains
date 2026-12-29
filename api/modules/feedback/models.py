from datetime import date, datetime
from uuid import UUID

from sqlalchemy import Index
from sqlalchemy.orm import Mapped, mapped_column

from core.models import ChangingRow, Moment, by_person, in_a_project, optional, own_id


class FeedbackItem(ChangingRow):
    """A supervisor's comment, word for word, as the researcher typed it in."""

    __tablename__ = "feedback_items"
    __table_args__ = (
        own_id("feedback_items"),
        Index("uq_feedback_items_1", "project_id", "number", unique=True),
        Index("ix_feedback_items_section_id", "section_id"),
        Index("ix_feedback_items_before_version_id", "before_version_id"),
        Index("ix_feedback_items_after_version_id", "after_version_id"),
        Index("ix_feedback_items_similar_to_id", "similar_to_id"),
        optional("feedback_items", "section_id", "document_sections"),
        optional("feedback_items", "before_version_id", "section_versions"),
        optional("feedback_items", "after_version_id", "section_versions"),
        optional("feedback_items", "similar_to_id", "feedback_items"),
    )

    project_id: Mapped[UUID] = in_a_project()
    number: Mapped[int]
    comment: Mapped[str]
    section_id: Mapped[UUID | None]
    received_on: Mapped[date | None]
    reply: Mapped[str | None]
    before_version_id: Mapped[UUID | None]
    after_version_id: Mapped[UUID | None]
    similar_to_id: Mapped[UUID | None]
    status: Mapped[str] = mapped_column(server_default="open")
    resolved_at: Mapped[datetime | None] = mapped_column(Moment)
    created_by: Mapped[UUID | None] = by_person()
