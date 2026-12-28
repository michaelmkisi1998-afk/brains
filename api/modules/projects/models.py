from datetime import datetime
from uuid import UUID

from sqlalchemy import ForeignKey, Index, func, text
from sqlalchemy.orm import Mapped, mapped_column

from core.models import ChangingRow, Moment


class Project(ChangingRow):
    __tablename__ = "projects"

    title: Mapped[str]
    research_area: Mapped[str | None]
    starting_point: Mapped[str]
    status: Mapped[str] = mapped_column(server_default="active")
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))


class ProjectMember(ChangingRow):
    __tablename__ = "project_members"
    __table_args__ = (
        Index("uq_project_members_project_id_id", "project_id", "id", unique=True),
        Index("uq_project_members_1", "project_id", "user_id", unique=True),
        Index("ix_project_members_q1", "user_id"),
        Index(
            "uq_project_members_p1",
            "project_id",
            unique=True,
            postgresql_where=text("role = 'owner' and revoked_at is null"),
        ),
    )

    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    role: Mapped[str]
    revoked_at: Mapped[datetime | None] = mapped_column(Moment)
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))


class ProjectSettings(ChangingRow):
    __tablename__ = "project_settings"
    __table_args__ = (
        Index("uq_project_settings_project_id_id", "project_id", "id", unique=True),
        Index("uq_project_settings_1", "project_id", unique=True),
        Index("ix_project_settings_institution_id", "institution_id"),
    )

    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    institution_id: Mapped[UUID | None] = mapped_column(ForeignKey("institutions.id"))
    rules_as_of: Mapped[datetime] = mapped_column(Moment, server_default=func.now())
    qualification_level: Mapped[str | None]
    language: Mapped[str] = mapped_column(server_default="en")
    citation_style: Mapped[str] = mapped_column(server_default="apa")
    chapter_layout: Mapped[str] = mapped_column(server_default="five")
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
