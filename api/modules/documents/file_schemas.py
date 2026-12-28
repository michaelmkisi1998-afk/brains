"""What the web app sends and gets when a file is uploaded or downloaded."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from core.bodies import Body
from core.files import TYPES
from core.models import File
from core.sandbox import FileType


class NewFile(Body):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
    type: FileType
    bytes: Annotated[int, Field(ge=1, strict=True)]
    sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]


class FileShown(BaseModel):
    id: UUID
    name: str
    type: FileType
    bytes: int
    status: Literal["waiting", "scanning", "clean", "rejected", "purged"]
    reason: str | None
    created_at: datetime

    @classmethod
    def of(cls, file: File) -> "FileShown":
        return cls.model_validate(
            {
                "id": file.id,
                "name": file.original_name or "",
                "type": TYPES[file.media_type],
                "bytes": file.size,
                "status": file.status,
                "reason": file.reject_reason,
                "created_at": file.created_at,
            }
        )


class LinkShown(BaseModel):
    url: str
    expires_at: datetime


class FileList(BaseModel):
    items: list[FileShown]


class FileAsked(BaseModel):
    file: FileShown
    upload: LinkShown | None
    """Send the file here with PUT. Empty if the project already has these bytes."""
