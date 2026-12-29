from datetime import datetime
from typing import Literal

from pydantic import BaseModel

Missing = Literal["not_exported", "being_made", "not_made", "checks_failed", "text_changed"]


class MissionShown(BaseModel):
    finished_at: datetime | None
    missing: Missing | None
    """What must happen first. Nothing when it can be confirmed, or is finished already."""
    checks: int
    """How many page checks passed on the newest files."""


class Service(BaseModel):
    """Private to each person. It is never in an exported file."""

    finished: int
    rank: str
    next_rank: str | None
    next_at: int | None
