"""Format rules, as read from the rule pack. The values live in data, not here."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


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
