from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from modules.audit.schemas import WeakPoint

Label = Literal["Practice score, not a university mark"]
LABEL: Label = "Practice score, not a university mark"


class LossShown(BaseModel):
    id: UUID
    part: str
    marks: float
    reason: str
    place: str
    """The heading of the section, or that the part is missing."""
    page: int | None
    issue_id: UUID | None
    """The weak point to open and fix."""
    settled: bool
    """The researcher has marked that weak point as resolved since."""


class PartShown(BaseModel):
    part: str
    marks: float
    awarded: float
    losses: list[LossShown]


class ScoreShown(BaseModel):
    label: Label = LABEL
    id: UUID
    created_at: datetime
    version: int
    score: float
    """Out of 100. Only the parts that exist were counted."""
    awarded: float
    available: float
    parts: list[PartShown]
    not_counted: list[str]
    """Parts of the mark sheet that this document does not have yet."""
    fix_first: list[LossShown]
    sheet_of: str | None
    """The school whose own mark sheet was used. Nothing for the common one."""
    changed_since: bool


class OlderScore(BaseModel):
    created_at: datetime
    version: int
    score: float


class Inspection(BaseModel):
    being_marked: bool
    error: str | None
    score: ScoreShown | None
    older: list[OlderScore]


class PartThere(BaseModel):
    part: str = Field(description="The name exactly as in the mark sheet")
    there: bool = Field(description="False if this document does not have that part at all yet")


class LostMark(BaseModel):
    part: str
    marks: float = Field(description="In steps of 0.5", allow_inf_nan=False)
    reason: str = Field(description="1 or 2 sentences: what is wrong at that place")
    issue_id: str | None = Field(description="The weak point in the material that explains it")
    weak_point: WeakPoint | None = Field(description="Only if no weak point in the material fits")


class Marking(BaseModel):
    parts: list[PartThere]
    lost: list[LostMark]
