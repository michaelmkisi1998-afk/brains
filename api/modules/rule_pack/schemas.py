"""Format rules, as read from the rule pack. The values live in data, not here."""

from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from core.bodies import Body
from modules.projects.schemas import Level


class FormatRules(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    paper_width_cm: float = Field(gt=0)
    paper_height_cm: float = Field(gt=0)
    font: str
    font_size_pt: float = Field(gt=0)
    line_spacing: float = Field(ge=1, le=3)
    justify: bool
    margin_left_cm: float = Field(ge=0)
    margin_right_cm: float = Field(ge=0)
    margin_top_cm: float = Field(ge=0)
    margin_bottom_cm: float = Field(ge=0)
    front_page_numbers: Literal["roman", "arabic", "none"]
    body_page_numbers: Literal["arabic", "none"]


Source = Literal["common", "school", "own"]
Kind = Literal["proposal", "dissertation"]


class SchoolShown(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    short_name: str


class SchoolList(BaseModel):
    items: list[SchoolShown]


class RuleShown(BaseModel):
    """One rule in force, where it comes from, and what it took the place of."""

    key: str
    category: str
    value: Any
    source: Source
    source_url: str | None = None
    source_page: str | None = None
    source_words: str | None = None
    document_year: int | None = None
    checked_on: date | None = None
    reason: str | None = None
    """Why the researcher chose their own value."""
    replaces: "RuleShown | None" = None


class RulesShown(BaseModel):
    kind: Kind
    level: Level | None
    school: SchoolShown | None
    rules: list[RuleShown]
    newer_rules: bool
    """There is a newer version of these rules, which this project has not accepted."""


class ChooseSchool(Body):
    school_id: UUID | None


class ChooseLevel(Body):
    level: Level | None


class NewOwnRule(Body):
    value: Any
    applies_to: Literal["all", "proposal", "dissertation"] = "all"
    reason: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""


type Words = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=3000)]


class WrittenRule(BaseModel):
    """One rule as the Rulebook keeps it, with its proof."""

    model_config = ConfigDict(extra="forbid")

    key: str
    applies_to: Literal["all", "proposal", "dissertation", "undergraduate", "masters", "phd"]
    value: Any
    # It is shown as a link, so nothing but a web address.
    source_url: Annotated[str, Field(pattern=r"^https?://\S+$", max_length=1000)] | None = None
    source_page: Words | None = None
    source_words: Words | None = None
    document_year: Annotated[int, Field(ge=1950, le=2100)] | None = None
    checked_on: date


class WrittenRules(BaseModel):
    rules: list[WrittenRule]


class RuleChange(BaseModel):
    key: str
    applies_to: str
    old: WrittenRule | None
    new: WrittenRule | None


class DraftShown(BaseModel):
    id: UUID
    rules: list[WrittenRule]
    changes: list[RuleChange]
    faults: list[str]
    """What must be put right before it can be published."""


class PublishedVersion(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    version: str
    published_at: datetime


class RuleBookLine(BaseModel):
    school: SchoolShown | None
    """Nothing for the common rules."""
    version: str | None
    published_at: datetime | None
    has_draft: bool


class RuleBookList(BaseModel):
    items: list[RuleBookLine]


class RuleBook(BaseModel):
    school: SchoolShown | None
    version: str | None
    rules: list[WrittenRule]
    """Those in use now."""
    draft: DraftShown | None
    versions: list[PublishedVersion]
    projects: int
    """How many projects follow them, and will be told of new ones."""


class NewSchool(Body):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]
    short_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=2, max_length=20)
    ]
    country: Annotated[str, Field(pattern="^[A-Z]{2}$")] = "TZ"


class SaveDraft(Body):
    rules: Annotated[list[WrittenRule], Field(max_length=200)]
    replaces: UUID | None = None
    """The draft that this one was made from. Refused if there is a newer one."""
