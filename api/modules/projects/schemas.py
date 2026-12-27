from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints

StartingPoint = Literal[
    "topic",
    "chapter_1",
    "chapter_2",
    "chapter_3",
    "instrument",
    "fieldwork",
    "data_cleaning",
    "quantitative",
    "qualitative",
    "chapter_4",
    "chapter_5",
    "assembly",
]
Level = Literal["certificate", "diploma", "undergraduate", "masters", "phd", "independent"]


class NewProject(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    starting_point: StartingPoint
    research_area: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None
    ) = None
    qualification_level: Level | None = None
    language: Literal["en", "sw"] = "en"


class ProjectShown(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    starting_point: StartingPoint
    research_area: str | None
    status: str
    created_at: datetime
    row_version: int


class ProjectList(BaseModel):
    items: list[ProjectShown]
    next: UUID | None
