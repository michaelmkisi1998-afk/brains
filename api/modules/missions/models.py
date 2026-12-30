from uuid import UUID

from sqlalchemy import ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column

from core.models import Row, in_a_project, needed, own_id


class Mission(Row):
    """A part of the research that its researcher called finished, after its checks passed."""

    __tablename__ = "missions"
    __table_args__ = (
        own_id("missions"),
        Index("uq_missions_1", "project_id", "document_id", unique=True),
        Index("ix_missions_q1", "confirmed_by"),
        needed("missions", "document_id", "documents"),
        needed("missions", "export_id", "export_packages"),
    )

    project_id: Mapped[UUID] = in_a_project()
    document_id: Mapped[UUID]
    export_id: Mapped[UUID]
    """The files whose checks all passed."""
    confirmed_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
