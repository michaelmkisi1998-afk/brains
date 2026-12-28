from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKey, ForeignKeyConstraint, Index, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from core.models import ChangingRow, Row


class Package(ChangingRow):
    __tablename__ = "export_packages"
    __table_args__ = (
        Index("uq_export_packages_project_id_id", "project_id", "id", unique=True),
        Index("ix_export_packages_q1", "project_id", "document_version_id"),
        ForeignKeyConstraint(
            ["project_id", "document_version_id"],
            ["document_versions.project_id", "document_versions.id"],
            name="fk_export_packages_document_version_id",
            ondelete="CASCADE",
        ),
    )

    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    kind: Mapped[str]
    document_version_id: Mapped[UUID | None]
    options: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    """The page rules as they were when it was asked for."""
    status: Mapped[str] = mapped_column(server_default="preparing")
    error: Mapped[str | None]
    rule_check: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))


class Artifact(Row):
    __tablename__ = "export_artifacts"
    __table_args__ = (
        Index("uq_export_artifacts_project_id_id", "project_id", "id", unique=True),
        Index("uq_export_artifacts_1", "project_id", "package_id", "path", unique=True),
        ForeignKeyConstraint(
            ["project_id", "package_id"],
            ["export_packages.project_id", "export_packages.id"],
            name="fk_export_artifacts_package_id",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["project_id", "file_id"],
            ["files.project_id", "files.id"],
            name="fk_export_artifacts_file_id",
            deferrable=True,
            initially="DEFERRED",
        ),
    )

    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    package_id: Mapped[UUID]
    path: Mapped[str]
    file_id: Mapped[UUID | None]
    sha256: Mapped[bytes | None]
    status: Mapped[str]
    is_sensitive: Mapped[bool] = mapped_column(server_default=text("false"))
    note: Mapped[str | None]
