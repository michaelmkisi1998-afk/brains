"""What the web app sends and gets about documents, their sections and their saved versions."""

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from core.bodies import Body
from modules.documents.schemas import Lost, SavedBlock

Kind = Literal["proposal", "dissertation", "chapter_set", "manuscript", "other"]
Line = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
FilledLine = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Level = Annotated[int, Field(ge=1, le=6)]


class NewDocument(Body):
    kind: Kind
    title: FilledLine
    file_id: UUID | None = None
    """An uploaded Word or PDF file to read. Without it, the document starts empty."""


class Missing(BaseModel):
    lost: dict[Lost, int] = {}
    notes: list[str] = []


class DocumentShown(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: Kind
    title: str
    source_file_id: UUID | None
    parse_status: Literal["not_needed", "queued", "parsed", "failed"]
    parse_error: str | None
    parse_warnings: Missing
    pages: int | None
    used_ocr: bool
    confirmed_at: datetime | None
    created_at: datetime


class SectionLine(BaseModel):
    """A section in the list of contents, without its text."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    heading: str
    level: int
    part: Literal["front", "body"]
    source_page: int | None
    unsure: bool
    row_version: int


class DocumentOpened(BaseModel):
    document: DocumentShown
    sections: list[SectionLine]


class SectionShown(SectionLine):
    blocks: list[SavedBlock]
    updated_at: datetime


class SectionText(Body):
    heading: Line
    level: Level
    blocks: list[SavedBlock] = Field(max_length=5000)

    @model_validator(mode="before")
    @classmethod
    def _can_be_saved_too(cls, value: Any) -> Any:
        waiting = [value]
        while waiting:
            one: Any = waiting.pop()
            if isinstance(one, dict):
                waiting += one.values()  # pyright: ignore[reportUnknownArgumentType, reportUnknownMemberType]
            elif isinstance(one, list):
                waiting += one  # pyright: ignore[reportUnknownArgumentType]
            elif isinstance(one, str) and "\x00" in one:
                raise ValueError("Postgres cannot save this character")
        return value


class NewSection(Body):
    after: UUID | None = None
    """The section that comes before the new one. Empty for the start of the document."""
    heading: FilledLine
    level: Level = 1


class Split(Body):
    """A paragraph that is really a heading. What follows it becomes the new section."""

    at: Annotated[int, Field(ge=0, strict=True)]
    level: Level


class Move(Body):
    after: UUID | None = None


class NewVersion(Body):
    label: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None


class VersionShown(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    number: int
    label: str | None
    created_at: datetime


class VersionList(BaseModel):
    items: list[VersionShown]


class DocumentList(BaseModel):
    items: list[DocumentShown]


class SavedSection(BaseModel):
    section_id: UUID
    heading: str
    level: int
    part: Literal["front", "body"]
    blocks: list[SavedBlock]


class VersionOpened(BaseModel):
    version: VersionShown
    sections: list[SavedSection]
