from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKey, Index, Numeric
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from core.models import ChangingRow, Row


class AiCall(Row):
    """What one call cost, and the IDs of what it read. Never the words."""

    __tablename__ = "ai_calls"
    __table_args__ = (
        Index("ix_ai_calls_q1", "user_id", "created_at"),
        Index("ix_ai_calls_q2", "created_at"),
    )

    project_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), index=True
    )
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    job_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("jobs.id", ondelete="SET NULL"), index=True
    )
    task: Mapped[str]
    prompt_version: Mapped[str]
    model: Mapped[str]
    context_ids: Mapped[list[Any]] = mapped_column(JSONB, server_default="[]")
    input_tokens: Mapped[int] = mapped_column(server_default="0")
    cached_tokens: Mapped[int] = mapped_column(server_default="0")
    output_tokens: Mapped[int] = mapped_column(server_default="0")
    cost_usd: Mapped[Decimal] = mapped_column(Numeric(12, 6), server_default="0")
    """While it runs, the most it could cost."""
    outcome: Mapped[str]


class AiBudget(ChangingRow):
    __tablename__ = "ai_budgets"
    __table_args__ = (
        Index(
            "uq_ai_budgets_1", "scope", "user_id", unique=True, postgresql_nulls_not_distinct=True
        ),
    )

    scope: Mapped[str]
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    """Only for a person with a limit of their own."""
    monthly_limit_usd: Mapped[Decimal] = mapped_column(Numeric(10, 2))
