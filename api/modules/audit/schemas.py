from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from modules.documents.service import Edit

Category = Literal[
    "title",
    "background",
    "problem",
    "objectives",
    "literature",
    "methodology",
    "consistency",
    "format",
    "references",
    "analysis",
    "results",
    "discussion",
]
Severity = Literal["critical", "major", "moderate", "minor"]
Certainty = Literal["definite", "recommendation", "judgement"]


class Recheck(BaseModel):
    status: Literal["checking", "done", "failed"]
    gone: bool | None = None
    why: str = ""


class IssueShown(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    audit_id: UUID | None
    number: int
    category: Category
    severity: Severity
    certainty: Certainty
    title: str
    explanation: str
    why_it_matters: str
    recommendation: str
    section_id: UUID | None
    section_name: str | None = None
    """Nothing if the section was removed since."""
    page: int | None
    paragraph: int | None
    status: Literal["open", "resolved"]
    recheck: Recheck | None
    resolved_at: datetime | None
    component_ids: list[UUID] = []


class AuditShown(BaseModel):
    id: UUID
    status: Literal["queued", "running", "succeeded", "failed"]
    version_id: UUID
    version: int
    created_at: datetime
    done: int
    steps: int
    now: str | None
    """The area that is being checked."""
    error: str | None
    changed_since: bool
    """The text is not the same any more as the version that was checked."""


class Recon(BaseModel):
    """The research check of one document: how it goes, and the weak points."""

    audit: AuditShown | None
    issues: list[IssueShown]


class WeakPoint(BaseModel):
    category: Category
    severity: Severity = Field(
        description="critical: the work could be rejected for it. major: an examiner would ask "
        "for a correction. moderate: it weakens the work. minor: polish"
    )
    certainty: Certainty = Field(
        description="definite: anyone who reads the text can see it is wrong or missing. "
        "recommendation: it would be better. judgement: only the researcher can decide"
    )
    title: str = Field(description="At most 12 words, such as: Sample size has no reason")
    explanation: str = Field(description="What is wrong or missing, in 1 to 4 sentences")
    why_it_matters: str = Field(description="1 or 2 sentences")
    recommendation: str = Field(description="What to do about it, in 1 to 3 sentences")
    section_id: str | None = Field(description="Null only if the whole part is missing")
    paragraph: int | None = Field(description="The number in square brackets")
    quote: str | None = Field(
        description="3 to 25 words copied exactly from that section. Null if something is missing"
    )
    component_ids: list[str] = Field(description="Parts of the study that it touches")


class WeakPoints(BaseModel):
    weak_points: list[WeakPoint]


class SectionEdits(BaseModel):
    section_id: str
    edits: list[Edit]


class PartChange(BaseModel):
    component_id: str
    content: str


class Solution(BaseModel):
    solution: str = Field(description="One sentence that starts with a verb")
    rationale: str = Field(description="Why this is the strongest valid answer, 1 to 4 sentences")
    remaining_weakness: str | None = Field(
        description="What this does not solve, or what only the researcher can add"
    )
    alternatives: list[str] = Field(description="Other valid methods, one sentence each. At most 3")
    sections: list[SectionEdits]
    parts: list[PartChange] = Field(
        description="Only if an objective, question or other part must itself be reworded"
    )


class Verdict(BaseModel):
    gone: bool
    why: str = Field(description="1 or 2 sentences")


class Finding(BaseModel):
    """A weak point with its place already checked, ready to be saved."""

    category: Category
    severity: Severity
    certainty: Certainty
    title: str
    explanation: str
    why_it_matters: str
    recommendation: str
    section_id: UUID | None = None
    paragraph: int | None = None
    component_ids: list[UUID] = []


Raw = dict[str, Any]
