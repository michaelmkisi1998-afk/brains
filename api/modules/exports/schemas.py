from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from core.bodies import Body
from modules.exports.checks import Check
from modules.fieldwork.schemas import RecordState


class ExportShown(BaseModel):
    id: UUID
    document_id: UUID
    version: int
    """The saved version of the document that it was made from."""
    status: Literal["preparing", "ready", "failed"]
    error: str | None
    pages: int | None
    checks: list[Check]
    """Every page rule, checked on the finished PDF. A broken one never stops a download."""
    created_at: datetime


class ExportList(BaseModel):
    items: list[ExportShown]


class ExportLink(BaseModel):
    url: str
    expires_at: datetime


class ResponseShown(BaseModel):
    """The response table, and the copy of the document with the changes in colour."""

    id: UUID
    document_id: UUID
    version: int
    status: Literal["preparing", "ready", "failed"]
    error: str | None
    comments: int
    open: int
    created_at: datetime


class ResponseList(BaseModel):
    items: list[ResponseShown]


class AskRecords(Body):
    form: UUID
    format: Literal["csv", "xlsx"]
    """csv: a zip with one CSV file for each table."""
    states: Annotated[list[RecordState], Field(min_length=1, max_length=6)] = Field(
        default=["new", "review", "accepted", "flagged"]
    )
    refusals: bool = False
    """Also a row, without answers, for each person who refused."""
    choices: Literal["values", "labels"] = "values"
    """How the answer to a question with one choice is shown."""
    language: Annotated[str, Field(pattern=r"^[a-z]{2,3}$")] | None = None
    """Of the labels. If it is left out: the first one of the newest version."""
    identifying: bool = False
    """Also the answers that say who a person is. That is written down."""


class RecordExportShown(BaseModel):
    id: UUID
    form: UUID
    format: Literal["csv", "xlsx"]
    states: list[RecordState]
    refusals: bool
    choices: Literal["values", "labels"]
    language: str | None
    identifying: bool
    left_out: int
    """Columns that say who a person is, and are not in the file."""
    status: Literal["preparing", "ready", "failed"]
    error: str | None
    records: int | None
    """In the file. This and the next four are known once it is ready."""
    incomplete: int | None
    """Those of which BRAINS keeps more than the file shows, such as a record that was too big.
    The column _incomplete says which."""
    refusals_left_out: int | None
    cut: int | None
    """Cells with more text than Excel can hold. The CSV export has all of it."""
    bytes: int | None
    created_at: datetime


class RecordExportList(BaseModel):
    items: list[RecordExportShown]
    """The newest first."""
