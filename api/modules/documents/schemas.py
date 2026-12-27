"""The parts of a document that BRAINS understands, whatever file it came from."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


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
    across: int = Field(default=1, ge=1)
    down: int = Field(default=1, ge=1)


class Table(Part):
    kind: Literal["table"] = "table"
    caption: str | None = None
    rows: list[list[Cell]]
    columns: int = Field(ge=1)
    header_rows: int = Field(default=1, ge=0)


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
    sections: list[Section]
    warnings: list[str] = []
