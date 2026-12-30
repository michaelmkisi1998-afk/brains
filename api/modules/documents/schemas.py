"""The parts of a document that BRAINS understands, whatever file it came from."""

import re
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

MOST_COLUMNS = 63  # The most that Word allows.
MOST_CELLS = 50_000
NEVER_SEEN = re.compile("[\x00-\x08\x0c\x0e-\x1f\ufffe\uffff]")
"""Control characters that some PDFs hold. Nobody sees them, and a Word file may not have them."""


def _can_be_printed(text: str) -> str:
    return NEVER_SEEN.sub("", text.replace("\x0b", "\n"))  # Word's own line break.


Words = Annotated[str, AfterValidator(_can_be_printed)]


class Part(BaseModel):
    model_config = ConfigDict(extra="forbid", ser_json_bytes="base64", val_json_bytes="base64")


class CitedSource(Part):
    reference_id: UUID
    locator: Words = Field(default="", max_length=100)
    """The place in the source, as it should be printed, such as "p. 23"."""


class Cite(Part):
    """A citation from the reference library. It holds which source is meant, and the words of the
    run are only how that looks in the university's style."""

    id: str = Field(min_length=1, max_length=64, pattern=r"^[\w-]+$")
    sources: list[CitedSource] = Field(min_length=1, max_length=20)
    narrative: bool = False
    """The name is part of the sentence, such as Mushi (2019)."""


class Run(Part):
    text: Words
    bold: bool = False
    italic: bool = False
    underline: bool = False
    raised: bool = False
    lowered: bool = False
    unsure: bool = False
    """Read from a picture of the page, and it may be wrong."""
    cite: Cite | None = None


class Placed(Part):
    page: int | None = Field(default=None, ge=1, le=100_000)
    """Where it starts in the original file, counted from 1."""
    sideways: bool = False
    """On a page that lies on its side, as wide tables often do."""


class Heading(Placed):
    kind: Literal["heading"] = "heading"
    level: int = Field(ge=1, le=6)
    text: Words
    unsure: bool = False
    """It only looks like a heading, so the researcher checks it first."""


class Paragraph(Placed):
    kind: Literal["paragraph"] = "paragraph"
    runs: list[Run]
    layout: Literal["normal", "centre", "left", "hanging"] = "normal"
    marker: Words | None = None


class Cell(Part):
    text: Words
    across: int = Field(default=1, ge=1, le=MOST_COLUMNS)
    down: int = Field(default=1, ge=1)
    unsure: bool = False


class Table(Placed):
    kind: Literal["table"] = "table"
    caption: Words | None = None
    rows: list[list[Cell]]
    columns: int = Field(ge=1, le=MOST_COLUMNS)
    header_rows: int = Field(default=1, ge=0)

    @model_validator(mode="after")
    def cells_fit(self) -> Self:
        if len(self.rows) * self.columns > MOST_CELLS:
            raise ValueError("This table is too large")
        free = [0] * self.columns  # The first row that is free in each column.
        for y, row in enumerate(self.rows):
            x = 0
            for cell in row:
                while x < self.columns and free[x] > y:
                    x += 1
                end = x + cell.across
                if end > self.columns or y + cell.down > len(self.rows) or max(free[x:end]) > y:
                    raise ValueError("The cells do not fit in this table")
                free[x:end] = [y + cell.down] * cell.across
                x = end
        return self


class Figure(Placed):
    kind: Literal["figure"] = "figure"
    caption: Words | None = None
    image: bytes
    width_cm: float = Field(gt=0)


class Contents(Placed):
    """A list that BRAINS fills in: contents, tables, figures, or the sources that are cited."""

    kind: Literal["contents"] = "contents"
    of: Literal["headings", "tables", "figures", "references"]


class SavedFigure(Placed):
    """A figure whose picture is in the file store."""

    kind: Literal["figure"] = "figure"
    caption: Words | None = None
    picture: UUID
    width_cm: float = Field(gt=0, le=100)


SavedBlock = Annotated[Paragraph | Table | SavedFigure | Contents, Field(discriminator="kind")]
"""What a section holds. A heading is never inside one, because it starts a new section."""

Block = Annotated[Heading | Paragraph | Table | Figure | Contents, Field(discriminator="kind")]


class Section(Part):
    part: Literal["front", "body"]
    sideways: bool = False
    blocks: list[Block]


Lost = Literal[
    "text_box",
    "comment",
    "footnote",
    "endnote",
    "equation",
    "chart",
    "drawing",
    "picture",
    "embedded_file",
    "tracked_change",
    "header_or_footer",
    "page",
]


class DocumentContent(Part):
    sections: list[Section] = Field(max_length=1000)
    warnings: list[str] = []
    lost: dict[Lost, Annotated[int, Field(ge=1)]] = {}
    """What the file had and this does not. The researcher sees the whole list."""
    pages: int | None = Field(default=None, ge=1)
    used_ocr: bool = False

    @model_validator(mode="after")
    def tables_fit(self) -> Self:
        blocks = [b for s in self.sections for b in s.blocks]
        if sum(len(b.rows) * b.columns for b in blocks if isinstance(b, Table)) > MOST_CELLS:
            raise ValueError("The tables in this document are too large")
        return self
