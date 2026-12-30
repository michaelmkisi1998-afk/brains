from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from core.bodies import Body
from modules.instruments.definition import FormDefinition, Named

FormKind = Literal[
    "questionnaire",
    "observation_checklist",
    "record_extraction",
    "interview_guide",
    "focus_group_guide",
]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Serves = dict[Named, Annotated[list[UUID], Field(max_length=20)]]
"""By the key of the question: the objectives, research questions, hypotheses and variables."""


class NewInstrument(Body):
    kind: FormKind
    title: Title
    starter: bool = False
    """Start with a few usual questions for this kind of form, not with an empty one."""


class DraftText(Body):
    title: Title
    """The name of the whole form, so it also changes for the versions before this one."""
    definition: FormDefinition
    serves: Serves = Field(default={}, max_length=500)


class InstrumentLine(BaseModel):
    id: UUID
    kind: FormKind
    title: str
    archived_at: datetime | None
    draft_number: int | None
    published_number: int | None
    """The newest one that was published."""


class Instruments(BaseModel):
    items: list[InstrumentLine]
    """The newest first."""


class PublishedLine(BaseModel):
    number: int
    published_at: datetime
    retired_at: datetime | None
    checksum: str
    """SHA-256 of the definition as JSON, with sorted names and no spaces."""


class FormDraft(BaseModel):
    number: int
    row_version: int
    updated_at: datetime
    definition: FormDefinition
    serves: Serves


class InstrumentShown(BaseModel):
    id: UUID
    kind: FormKind
    title: str
    archived_at: datetime | None
    draft: FormDraft | None
    published: list[PublishedLine]
    """The newest first."""


class PublishedShown(PublishedLine):
    definition: FormDefinition
    serves: Serves


class Finding(BaseModel):
    code: str
    stops: bool
    """True if the form cannot be published until this is put right. If not, it is advice."""
    text: str
    key: str | None = None
    """The question it is about."""
    section: int | None = None
    """The section it is about, counted from 1."""
    component_id: UUID | None = None
    """The part of the study it is about."""


class Covered(BaseModel):
    component_id: UUID
    kind: Literal["objective", "question", "hypothesis", "variable"]
    name: str
    questions: list[str]
    """The keys of the questions that name this part themselves."""
    served: bool
    """Also true if a question serves something that leads to this part."""


class FormCheck(BaseModel):
    number: int
    row_version: int
    """The draft that was checked."""
    can_publish: bool
    problems: list[Finding]
    advice: list[Finding]
    coverage: list[Covered]
