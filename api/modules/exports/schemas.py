from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from modules.exports.checks import Check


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
