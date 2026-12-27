"""The parts of a document that BRAINS understands, whatever file it came from."""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

MOST_COLUMNS = 63  # The most that Word allows.
MOST_CELLS = 50_000


class Part(BaseModel):
    model_config = ConfigDict(extra="forbid", ser_json_bytes="base64", val_json_bytes="base64")


class Run(Part):
    text: str
    bold: bool = False
    italic: bool = False
    underline: bool = False
    raised: bool = False
    lowered: bool = False


class Heading(Part):
    kind: Literal["heading"] = "heading"
    level: int = Field(ge=1, le=6)
    text: str


class Paragraph(Part):
    kind: Literal["paragraph"] = "paragraph"
    runs: list[Run]
    layout: Literal["normal", "centre", "left", "hanging"] = "normal"
    marker: str | None = None


class Cell(Part):
    text: str
    across: int = Field(default=1, ge=1, le=MOST_COLUMNS)
    down: int = Field(default=1, ge=1)


class Table(Part):
    kind: Literal["table"] = "table"
    caption: str | None = None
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


class Figure(Part):
    kind: Literal["figure"] = "figure"
    caption: str | None = None
    image: bytes
    width_cm: float = Field(gt=0)


class Contents(Part):
    """A list that BRAINS fills in: contents, tables or figures."""

    kind: Literal["contents"] = "contents"
    of: Literal["headings", "tables", "figures"]


Block = Annotated[Heading | Paragraph | Table | Figure | Contents, Field(discriminator="kind")]


class Section(Part):
    part: Literal["front", "body"]
    sideways: bool = False
    blocks: list[Block]


class DocumentContent(Part):
    sections: list[Section] = Field(max_length=1000)
    warnings: list[str] = []

    @model_validator(mode="after")
    def tables_fit(self) -> Self:
        blocks = [b for s in self.sections for b in s.blocks]
        if sum(len(b.rows) * b.columns for b in blocks if isinstance(b, Table)) > MOST_CELLS:
            raise ValueError("The tables in this document are too large")
        return self
