"""The shapes of the reference library, as the app sends and shows them."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints, field_validator

from core.bodies import Body
from modules.documents.schemas import Cite, Run
from modules.references.regions import Region
from modules.references.schemas import LONGEST_DOI, Details, Difference, NoReply
from modules.references.styles import Style
from modules.references.suppliers import link

MOST_LETTERS = 60_000
Verification = Literal["verified", "different", "not_found", "user_provided", "unverified"]


class Search(Body):
    about: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]
    """Words about the topic, or a DOI. Only this leaves BRAINS."""


class NewReference(Body):
    details: Details
    objective_ids: list[UUID] = Field(default=[], max_length=50)

    @field_validator("details")
    @classmethod
    def _like_a_real_source(cls, value: Details) -> Details:
        if not value.title.strip() or len(value.title) > 1000:
            raise ValueError("A source needs a title of at most 1,000 letters")
        if len(value.model_dump_json()) > MOST_LETTERS:
            raise ValueError("This is too long for one source")
        if len(value.doi) > LONGEST_DOI:
            raise ValueError("This is too long for a DOI")
        if value.url and not link(value.url):
            raise ValueError("A web address starts with http:// or https://")
        if value.year is not None and not 1000 <= value.year <= 2200:
            raise ValueError("This year cannot be right")
        return value


class ReferenceText(NewReference):
    region: Region | None = None


class Written(Body):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100_000)]
    """A reference list, with one source on each line."""


class WrittenAdded(BaseModel):
    added: int
    already: int
    unreadable: list[str]
    """Lines in which BRAINS could not tell the title. They were not added."""


class Held(Body):
    file_id: UUID | None = None
    """The source as a PDF, if it can be read here."""


class ReferenceShown(BaseModel):
    id: UUID
    row_version: int
    details: Details
    region: Region | None
    verification: Verification
    access_level: Literal["metadata", "abstract", "full_text"]
    file_id: UUID | None
    objective_ids: list[UUID]
    checking: Literal["checking", "failed"] | None
    checked_at: datetime | None
    explanation: str | None
    """What the last check found, in words."""
    differences: list[Difference]
    missing: list[NoReply]
    retracted: bool | None
    real: Details | None
    """What the suppliers say that it is."""
    abstract: str | None
    open_copy: str | None


class Coverage(BaseModel):
    """What the literature on one objective has, from the whole world down to Tanzania."""

    objective_id: UUID
    objective: str
    sources: int
    worldwide: int
    regional: int
    tanzanian: int
    unplaced: int
    """Nobody has said yet where these studies were done."""


class Library(BaseModel):
    items: list[ReferenceShown]
    coverage: list[Coverage]


class SectionCites(Body):
    """Every citation of one section, in order, as the person has it on the screen now."""

    cites: list[Cite] = Field(max_length=2000)


class CiteShown(BaseModel):
    id: str
    runs: list[Run]
    """Empty if none of its sources is in the library."""


class CitesShown(BaseModel):
    style: Style
    cites: list[CiteShown]
