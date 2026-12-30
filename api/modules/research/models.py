"""The parts of a study, as data: its title, problem, objectives, variables and so on."""

from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKeyConstraint, Index, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from core.models import (
    ChangingRow,
    Row,
    by_person,
    in_a_project,
    needed,
    optional,
    own_id,
)


class Component(ChangingRow):
    __tablename__ = "research_components"
    __table_args__ = (
        own_id("research_components"),
        Index("uq_research_components_1", "project_id", "id", "kind", unique=True),
        Index("ix_research_components_source_section_id", "source_section_id"),
        Index("ix_research_components_q1", "project_id", "kind", "position"),
        Index(
            "uq_research_components_p1",
            "project_id",
            unique=True,
            postgresql_where=text("kind = 'title' and status = 'confirmed'"),
        ),
        optional("research_components", "source_section_id", "document_sections"),
    )

    project_id: Mapped[UUID] = in_a_project()
    kind: Mapped[str]
    label: Mapped[str | None]
    content: Mapped[str]
    position: Mapped[int] = mapped_column(server_default="0")
    version: Mapped[int] = mapped_column(server_default="1")
    status: Mapped[str] = mapped_column(server_default="suggested")
    source_section_id: Mapped[UUID | None]
    source_page: Mapped[int | None]
    source_excerpt: Mapped[str | None]
    created_by: Mapped[UUID | None] = by_person()


class ComponentVersion(Row):
    """How it was worded before. Never changed."""

    __tablename__ = "research_component_versions"
    __table_args__ = (
        own_id("research_component_versions"),
        Index("uq_research_component_versions_1", "component_id", "version", unique=True),
        Index("ix_research_component_versions_proposal_id", "proposal_id"),
        needed("research_component_versions", "component_id", "research_components"),
        optional("research_component_versions", "proposal_id", "solution_proposals"),
    )

    project_id: Mapped[UUID] = in_a_project()
    component_id: Mapped[UUID]
    version: Mapped[int]
    content: Mapped[str]
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    proposal_id: Mapped[UUID | None]
    created_by: Mapped[UUID | None] = by_person()


def _is_a_component(table: str) -> ForeignKeyConstraint:
    """The same ID as its component, which must be of the same kind."""
    return ForeignKeyConstraint(
        ["project_id", "id", "kind"],
        [f"research_components.{column}" for column in ("project_id", "id", "kind")],
        name=f"fk_{table}_component",
        ondelete="CASCADE",
    )


class Objective(ChangingRow):
    __tablename__ = "research_objectives"
    __table_args__ = (
        own_id("research_objectives"),
        Index("ix_research_objectives_general_objective_id", "general_objective_id"),
        _is_a_component("research_objectives"),
        optional("research_objectives", "general_objective_id", "research_objectives"),
    )

    project_id: Mapped[UUID] = in_a_project()
    kind: Mapped[str] = mapped_column(server_default="objective")
    scope: Mapped[str]
    general_objective_id: Mapped[UUID | None]
    created_by: Mapped[UUID | None] = by_person()


class Question(ChangingRow):
    __tablename__ = "research_questions"
    __table_args__ = (
        own_id("research_questions"),
        Index("ix_research_questions_objective_id", "objective_id"),
        _is_a_component("research_questions"),
        optional("research_questions", "objective_id", "research_objectives"),
    )

    project_id: Mapped[UUID] = in_a_project()
    kind: Mapped[str] = mapped_column(server_default="question")
    objective_id: Mapped[UUID | None]
    created_by: Mapped[UUID | None] = by_person()


class Hypothesis(ChangingRow):
    __tablename__ = "hypotheses"
    __table_args__ = (
        own_id("hypotheses"),
        Index("ix_hypotheses_objective_id", "objective_id"),
        Index("ix_hypotheses_question_id", "question_id"),
        _is_a_component("hypotheses"),
        optional("hypotheses", "objective_id", "research_objectives"),
        optional("hypotheses", "question_id", "research_questions"),
    )

    project_id: Mapped[UUID] = in_a_project()
    kind: Mapped[str] = mapped_column(server_default="hypothesis")
    objective_id: Mapped[UUID | None]
    question_id: Mapped[UUID | None]
    null_statement: Mapped[str | None]
    created_by: Mapped[UUID | None] = by_person()


class Variable(ChangingRow):
    __tablename__ = "research_variables"
    __table_args__ = (
        own_id("research_variables"),
        Index("uq_research_variables_1", "project_id", "name", unique=True),
        _is_a_component("research_variables"),
    )

    project_id: Mapped[UUID] = in_a_project()
    kind: Mapped[str] = mapped_column(server_default="variable")
    name: Mapped[str]
    role: Mapped[str]
    measurement: Mapped[str | None]
    operational_definition: Mapped[str | None]
    unit: Mapped[str | None]
    created_by: Mapped[UUID | None] = by_person()


class Method(ChangingRow):
    __tablename__ = "research_methods"
    __table_args__ = (own_id("research_methods"), _is_a_component("research_methods"))

    project_id: Mapped[UUID] = in_a_project()
    kind: Mapped[str]
    method_key: Mapped[str | None]
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    created_by: Mapped[UUID | None] = by_person()


class Link(ChangingRow):
    """`from` depends on `to`: a question answers an objective."""

    __tablename__ = "research_links"
    __table_args__ = (
        own_id("research_links"),
        Index(
            "uq_research_links_1",
            *("from_component_id", "to_component_id", "relation"),
            unique=True,
        ),
        Index("ix_research_links_to_component_id", "to_component_id"),
        needed("research_links", "from_component_id", "research_components"),
        needed("research_links", "to_component_id", "research_components"),
    )

    project_id: Mapped[UUID] = in_a_project()
    from_component_id: Mapped[UUID]
    to_component_id: Mapped[UUID]
    relation: Mapped[str]
    status: Mapped[str] = mapped_column(server_default="suggested")
    created_by: Mapped[UUID | None] = by_person()


class SectionComponent(ChangingRow):
    """This section writes about that part."""

    __tablename__ = "section_components"
    __table_args__ = (
        own_id("section_components"),
        Index("uq_section_components_1", "section_id", "component_id", unique=True),
        Index("ix_section_components_component_id", "component_id"),
        needed("section_components", "section_id", "document_sections"),
        needed("section_components", "component_id", "research_components"),
    )

    project_id: Mapped[UUID] = in_a_project()
    section_id: Mapped[UUID]
    component_id: Mapped[UUID]
    created_by: Mapped[UUID | None] = by_person()
