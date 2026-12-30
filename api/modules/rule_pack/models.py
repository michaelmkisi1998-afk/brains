from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKey, Index, SmallInteger, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from core.models import ChangingRow, Moment, Row


class School(Row):
    __tablename__ = "institutions"
    __table_args__ = (
        Index("uq_institutions_name", "name", unique=True),
        Index("uq_institutions_short_name", "country", "short_name", unique=True),
    )

    name: Mapped[str]
    short_name: Mapped[str]
    country: Mapped[str] = mapped_column(server_default="TZ")


class RulePack(Row):
    __tablename__ = "rule_packs"
    __table_args__ = (
        Index("ix_rule_packs_institution_id", "institution_id"),
        Index(
            "uq_rule_packs_p1",
            text("coalesce(institution_id, '00000000-0000-0000-0000-000000000000'::uuid)"),
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
        Index(
            "uq_rule_packs_version",
            text("coalesce(institution_id, '00000000-0000-0000-0000-000000000000'::uuid)"),
            "version",
            unique=True,
        ),
    )

    institution_id: Mapped[UUID | None] = mapped_column(ForeignKey("institutions.id"))
    version: Mapped[str]
    status: Mapped[str] = mapped_column(server_default="draft")
    published_at: Mapped[datetime | None] = mapped_column(Moment)
    """Set by the database when the pack stops being a draft."""


class Rule(Row):
    __tablename__ = "rule_pack_rules"
    __table_args__ = (
        Index("uq_rule_pack_rules_1", "rule_pack_id", "rule_key", "applies_to", unique=True),
    )

    rule_pack_id: Mapped[UUID] = mapped_column(ForeignKey("rule_packs.id", ondelete="CASCADE"))
    category: Mapped[str]
    rule_key: Mapped[str]
    applies_to: Mapped[str] = mapped_column(server_default="all")
    value: Mapped[Any] = mapped_column(JSONB)
    source_url: Mapped[str | None]
    source_page: Mapped[str | None]
    source_words: Mapped[str | None]
    document_year: Mapped[int | None] = mapped_column(SmallInteger)
    checked_on: Mapped[date]


class OwnRule(ChangingRow):
    __tablename__ = "project_rule_overrides"
    __table_args__ = (
        Index("uq_project_rule_overrides_project_id_id", "project_id", "id", unique=True),
        Index("uq_project_rule_overrides_1", "project_id", "rule_key", "applies_to", unique=True),
    )

    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    rule_key: Mapped[str]
    applies_to: Mapped[str] = mapped_column(server_default="all")
    value: Mapped[Any] = mapped_column(JSONB)
    reason: Mapped[str | None]
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
