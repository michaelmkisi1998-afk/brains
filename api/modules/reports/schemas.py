from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from core.bodies import Body

PartName = Literal[
    "background",
    "problem_statement",
    "significance",
    "scope",
    "limitations",
    "definitions",
    "theoretical_review",
    "empirical_review",
    "conceptual_framework",
    "research_gap",
    "design",
    "study_area",
    "population",
    "sample_size",
    "sampling",
    "data_collection",
    "validity",
    "analysis",
    "ethics",
]


class Drafted(BaseModel):
    """What the AI writes."""

    paragraphs: list[str]
    missing: list[str] = Field(description="What a better draft would need, in short sentences")


class AskedFor(Body):
    part: PartName
    objective_id: UUID | None = None
    """Which objective the literature is about."""
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""
    """What the researcher wants the draft to keep in mind."""
    keep: bool = False
    """Adds the draft below the text that is there, instead of offering it in its place."""


class DraftPartShown(BaseModel):
    key: PartName
    name: str
    ready: bool
    needs: list[str]
    """What the study has to say first, in words."""
