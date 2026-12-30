from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from core.bodies import Body

Kind = Literal[
    "title",
    "abstract",
    "background",
    "problem_statement",
    "objective",
    "question",
    "hypothesis",
    "significance",
    "scope",
    "limitation",
    "theoretical_framework",
    "conceptual_framework",
    "literature_theme",
    "research_gap",
    "design",
    "study_area",
    "population",
    "sampling",
    "sample_size",
    "data_source",
    "collection_method",
    "instrument_note",
    "variable",
    "analysis_note",
    "ethics",
    "finding",
    "discussion",
    "conclusion",
    "recommendation",
]
Relation = Literal[
    "supports", "answers", "tests", "measures", "uses", "addresses", "contradicts", "concludes"
]
Content = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10_000)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class Details(BaseModel):
    """More about one kind of part. Most kinds need none."""

    model_config = ConfigDict(extra="forbid")


class ObjectiveDetails(Details):
    scope: Literal["general", "specific"] = "specific"
    general_objective_id: UUID | None = None


class QuestionDetails(Details):
    objective_id: UUID | None = None


class HypothesisDetails(Details):
    objective_id: UUID | None = None
    question_id: UUID | None = None
    null_statement: Content | None = None


class VariableDetails(Details):
    name: Short
    role: Literal[
        "dependent", "independent", "confounder", "mediator", "moderator", "descriptive"
    ] = "descriptive"
    measurement: Literal["nominal", "ordinal", "interval", "ratio"] | None = None
    operational_definition: Content | None = None
    unit: Short | None = None


class MethodDetails(Details):
    method_key: Short | None = None


class NewComponent(Body):
    kind: Kind
    content: Content
    label: Short | None = None
    details: dict[str, Any] = Field(default_factory=dict[str, Any])
    section_id: UUID | None = None
    """The section where the study says this."""


class ComponentText(Body):
    content: Content
    details: dict[str, Any] | None = None
    """Left out to keep the ones it has."""


class ComponentShown(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: Kind
    label: str | None
    content: str
    details: dict[str, Any] = {}
    position: int
    version: int
    status: Literal["suggested", "confirmed", "removed"]
    source_section_id: UUID | None
    source_page: int | None
    source_excerpt: str | None
    section_ids: list[UUID] = []


class NewLink(Body):
    from_id: UUID
    to_id: UUID
    relation: Relation


class LinkShown(BaseModel):
    """`from` depends on `to`."""

    id: UUID | None
    """Nothing for a link that is part of the item itself, such as a question's objective."""
    from_id: UUID
    to_id: UUID
    relation: Relation
    status: Literal["suggested", "confirmed"]


class Gap(BaseModel):
    """Something that has nothing to stand on, or that nothing follows from."""

    component_id: UUID | None
    kind: Literal[
        "no_general_objective",
        "objective_without_question",
        "objective_without_analysis",
        "question_without_objective",
        "hypothesis_without_question",
        "variable_without_definition",
        "no_problem",
        "no_gap",
    ]


class MarkShown(BaseModel):
    target_kind: Literal["section", "component"]
    target_id: UUID
    document_id: UUID | None
    """Where the section is. Nothing for a part of the study."""
    name: str
    cause_id: UUID
    cause_name: str


class OperationMap(BaseModel):
    components: list[ComponentShown]
    links: list[LinkShown]
    gaps: list[Gap]
    out_of_date: list[MarkShown]


class Affected(BaseModel):
    """Shown before a change is made, and marked after it."""

    components: list[ComponentShown]
    sections: list[tuple[UUID, str]]


class Looked(Body):
    target_kind: Literal["section", "component"]
    target_id: UUID


class FoundPart(BaseModel):
    """What the AI read in the document. `key` is only for links between these parts."""

    key: str = Field(description="A short name of your own, such as O1 or Q2")
    kind: Kind
    content: str = Field(description="In the document's own words, shortened only if very long")
    section_id: str
    quote: str = Field(description="5 to 30 words copied exactly from that section")
    scope: Literal["general", "specific"] | None = Field(description="Only for an objective")
    name: str | None = Field(description="Only for a variable: its short name")
    role: (
        Literal["dependent", "independent", "confounder", "mediator", "moderator", "descriptive"]
        | None
    ) = Field(description="Only for a variable")
    measurement: Literal["nominal", "ordinal", "interval", "ratio"] | None = Field(
        description="Only for a variable, and only if the text makes it clear"
    )
    definition: str | None = Field(description="Only for a variable: how the study measures it")


class FoundLink(BaseModel):
    from_key: str
    to_key: str
    relation: Relation


class FoundParts(BaseModel):
    parts: list[FoundPart]
    links: list[FoundLink] = Field(
        description="`from` depends on `to`: a question answers an objective, a hypothesis tests "
        "a question, a variable measures an objective, an analysis note or sampling supports one"
    )
    sections: list["FoundSection"] = Field(
        description="Other sections that also write about a part, such as a results section that "
        "answers an objective"
    )


class FoundSection(BaseModel):
    section_id: str
    keys: list[str]
