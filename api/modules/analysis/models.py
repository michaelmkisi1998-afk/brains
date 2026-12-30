from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKey, Index, Numeric, text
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


class SampleSize(Row):
    """One calculation, with every input and reason. A new one never replaces it."""

    __tablename__ = "sample_size_calculations"
    __table_args__ = (
        own_id("sample_size_calculations"),
        Index("ix_sample_size_calculations_reference_id", "reference_id"),
        optional("sample_size_calculations", "reference_id", "reference_items"),
    )

    project_id: Mapped[UUID] = in_a_project()
    method: Mapped[str]
    inputs: Mapped[Any] = mapped_column(JSONB)
    formula: Mapped[str]
    adjustments: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    expected_value_source: Mapped[str]
    reference_id: Mapped[UUID | None]
    result_n: Mapped[int]
    created_by: Mapped[UUID | None] = by_person()


class Plan(ChangingRow):
    """A version of the analysis plan. Once locked, only a newer one can take over."""

    __tablename__ = "analysis_plans"
    __table_args__ = (
        own_id("analysis_plans"),
        Index("uq_analysis_plans_1", "project_id", "number", unique=True),
        Index("ix_analysis_plans_previous_plan_id", "previous_plan_id"),
        Index("ix_analysis_plans_primary_outcome_id", "primary_outcome_id"),
        Index(
            "uq_analysis_plans_p1",
            "project_id",
            unique=True,
            postgresql_where=text("status = 'locked' and superseded_at is null"),
        ),
        optional("analysis_plans", "previous_plan_id", "analysis_plans"),
        optional("analysis_plans", "primary_outcome_id", "research_variables"),
    )

    project_id: Mapped[UUID] = in_a_project()
    number: Mapped[int]
    status: Mapped[str] = mapped_column(server_default="draft")
    previous_plan_id: Mapped[UUID | None]
    made_after_data: Mapped[bool] = mapped_column(server_default=text("false"))
    significance_level: Mapped[Decimal] = mapped_column(Numeric(4, 3), server_default=text("0.05"))
    primary_outcome_id: Mapped[UUID | None]
    subgroups: Mapped[list[Any]] = mapped_column(JSONB, server_default="[]")
    missing_data_approach: Mapped[str | None]
    plan_sha256: Mapped[bytes | None]
    locked_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    locked_at: Mapped[datetime | None] = mapped_column(Moment)
    superseded_at: Mapped[datetime | None] = mapped_column(Moment)
    created_by: Mapped[UUID | None] = by_person()


class PlanStep(ChangingRow):
    __tablename__ = "analysis_plan_steps"
    __table_args__ = (
        own_id("analysis_plan_steps"),
        Index("uq_analysis_plan_steps_1", "plan_id", "position", unique=True),
        Index("ix_analysis_plan_steps_objective_id", "objective_id"),
        Index("ix_analysis_plan_steps_question_id", "question_id"),
        Index("ix_analysis_plan_steps_hypothesis_id", "hypothesis_id"),
        needed("analysis_plan_steps", "plan_id", "analysis_plans"),
        needed("analysis_plan_steps", "objective_id", "research_objectives"),
        optional("analysis_plan_steps", "question_id", "research_questions"),
        optional("analysis_plan_steps", "hypothesis_id", "hypotheses"),
    )

    project_id: Mapped[UUID] = in_a_project()
    plan_id: Mapped[UUID]
    position: Mapped[int]
    objective_id: Mapped[UUID]
    question_id: Mapped[UUID | None]
    hypothesis_id: Mapped[UUID | None]
    method: Mapped[str]
    backup_method: Mapped[str | None]
    assumptions: Mapped[list[Any]] = mapped_column(JSONB, server_default="[]")
    params: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    rationale: Mapped[str]
    is_exploratory: Mapped[bool] = mapped_column(server_default=text("false"))
    created_by: Mapped[UUID | None] = by_person()


class StepVariable(ChangingRow):
    __tablename__ = "plan_step_variables"
    __table_args__ = (
        own_id("plan_step_variables"),
        Index("uq_plan_step_variables_1", "step_id", "variable_id", "role", unique=True),
        Index("ix_plan_step_variables_plan_id", "plan_id"),
        Index("ix_plan_step_variables_variable_id", "variable_id"),
        needed("plan_step_variables", "plan_id", "analysis_plans"),
        needed("plan_step_variables", "step_id", "analysis_plan_steps"),
        needed("plan_step_variables", "variable_id", "research_variables"),
    )

    project_id: Mapped[UUID] = in_a_project()
    plan_id: Mapped[UUID]
    """The same plan as the step's. Kept here so that the lock is found at once."""
    step_id: Mapped[UUID]
    variable_id: Mapped[UUID]
    role: Mapped[str]
    created_by: Mapped[UUID | None] = by_person()


class PlanChange(Row):
    """Why a locked plan was replaced, and whether the data had been seen."""

    __tablename__ = "analysis_plan_changes"
    __table_args__ = (
        own_id("analysis_plan_changes"),
        Index("uq_analysis_plan_changes_1", "to_plan_id", unique=True),
        Index("ix_analysis_plan_changes_from_plan_id", "from_plan_id"),
        Index("ix_analysis_plan_changes_proposal_id", "proposal_id"),
        needed("analysis_plan_changes", "from_plan_id", "analysis_plans"),
        needed("analysis_plan_changes", "to_plan_id", "analysis_plans"),
        optional("analysis_plan_changes", "proposal_id", "solution_proposals"),
    )

    project_id: Mapped[UUID] = in_a_project()
    from_plan_id: Mapped[UUID]
    to_plan_id: Mapped[UUID]
    reason: Mapped[str]
    data_already_seen: Mapped[bool]
    changes: Mapped[Any] = mapped_column(JSONB)
    proposal_id: Mapped[UUID | None]
    created_by: Mapped[UUID | None] = by_person()
