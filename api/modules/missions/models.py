from uuid import UUID

from sqlalchemy import ForeignKey, ForeignKeyConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column

from core.models import Row


def _inside(column: str, other: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["project_id", column],
        [f"{other}.project_id", f"{other}.id"],
        name=f"fk_missions_{column}",
        ondelete="CASCADE",
    )


class Mission(Row):
    """A part of the research that its researcher called finished, after its checks passed."""

    __tablename__ = "missions"
    __table_args__ = (
        Index("uq_missions_project_id_id", "project_id", "id", unique=True),
        Index("uq_missions_1", "project_id", "document_id", unique=True),
        Index("ix_missions_q1", "confirmed_by"),
        _inside("document_id", "documents"),
        _inside("export_id", "export_packages"),
    )

    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    document_id: Mapped[UUID]
    export_id: Mapped[UUID]
    """The files whose checks all passed."""
    confirmed_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
