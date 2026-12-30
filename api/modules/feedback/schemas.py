from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from core.bodies import Body
from modules.audit.schemas import Solution

Comment = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]
Reply = Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)]


class Pasted(Body):
    text: Annotated[str, StringConstraints(max_length=100_000)]


class Separated(BaseModel):
    comments: list[str]


class NewComment(Body):
    comment: Comment
    """The supervisor's own words."""
    section_id: UUID | None = None
    received_on: date | None = None


class NewComments(Body):
    items: list[NewComment] = Field(min_length=1, max_length=200)


class CommentText(Body):
    comment: Comment
    section_id: UUID | None
    received_on: date | None
    reply: Reply | None


class Changed(BaseModel):
    """What is different in one section, paragraph by paragraph."""

    section_id: UUID
    document_id: UUID | None
    """Nothing if the section was removed since."""
    section_name: str
    before: list[str]
    after: list[str]


class CommentShown(BaseModel):
    id: UUID
    number: int
    comment: str
    section_id: UUID | None
    section_name: str | None
    received_on: date | None
    reply: str | None
    status: Literal["open", "resolved"]
    resolved_at: datetime | None
    row_version: int
    like_number: int | None
    """An older comment, already resolved, that says nearly the same."""


class CommentWithChanges(CommentShown):
    changes: list[Changed]


class Orders(BaseModel):
    items: list[CommentShown]
    """Open ones first."""


class SolutionWithReply(Solution):
    reply: str = Field(
        description="The researcher's answer to the supervisor: polite, 1 to 4 sentences, saying "
        "what was changed and in which section. If the comment is not right for this study, the "
        "reason and the evidence for it, and then no change to the text"
    )
