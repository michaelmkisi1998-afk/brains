"""Turns an uploaded file into DocumentContent. The file itself is opened only in the sandbox."""

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from core.sandbox import FileType, SandboxError, read_file
from modules.documents.schemas import DocumentContent, Figure

SENTENCES = {
    "broken": "This file is damaged, so it could not be read. "
    "Open it, save it again under a new name, and upload the new copy.",
    "too_big": "This file holds more than BRAINS can read. Split it into smaller files.",
    "too_slow": "This file took too long to read. Split it into smaller files.",
    "too_many_pages": "This file has more than 200 pages. Split it into smaller files.",
    "empty": "No words, tables or pictures were found in this file.",
}
Reason = Literal["broken", "too_big", "too_slow", "too_many_pages", "empty"]
ReaderFile = Literal[
    "reader",
    "draft",
    "numbering",
    "page_lines",
    "pictures",
    "read_file",
    "read_pdf",
    "read_scan",
    "schemas",
    "word_pages",
]
PICTURES = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")
# Characters that neither the database nor a Word file can hold.
CONTROL = re.compile(rb"(?<!\\)(?:\\\\)*\\(?:[bf]|u00(?:0[0-8bcef]|1[0-9a-f]))", re.IGNORECASE)


class CannotRead(Exception):
    """This file will never be read, so trying again would not help.

    `str()` gives a sentence for the researcher. `where` is for the log, and holds no words from
    the file.
    """

    def __init__(self, reason: Reason, where: str = "") -> None:
        super().__init__(SENTENCES[reason])
        self.reason: Reason = reason
        self.where = where


class _Content(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: DocumentContent


class _Cannot(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    cannot: Reason
    file: ReaderFile | None = None
    line: int = Field(default=0, ge=0, le=9999)


def _checked(raw: bytes) -> DocumentContent | _Cannot | None:
    if CONTROL.search(raw):
        return None
    try:
        if raw.startswith(b'{"cannot"'):
            return _Cannot.model_validate_json(raw)
        content = _Content.model_validate_json(raw).content
    except ValidationError:
        return None
    figures = (b for s in content.sections for b in s.blocks if isinstance(b, Figure))
    return content if all(f.image.startswith(PICTURES) for f in figures) else None


def read(data: bytes, type: FileType) -> DocumentContent:
    """Raises CannotRead for a file that will never work, and SandboxError if trying again may."""
    answer = _checked(read_file(data, type))
    if answer is None:
        # Raised here, not where the fault was found, because that error quotes the document.
        raise SandboxError("The sandbox gave an unknown answer")
    if isinstance(answer, _Cannot):
        raise CannotRead(answer.cannot, f"{answer.file}:{answer.line}" if answer.file else "")
    return answer
