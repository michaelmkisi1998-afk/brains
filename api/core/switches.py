"""Switches for the whole app, changed in HQ. The server obeys them, not only the screens.

Turning something off never deletes work, and what is already running finishes.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.models import AppSetting
from core.problems import Problem


class Switches(BaseModel):
    """The values here are the usual ones, used until HQ changes them."""

    model_config = ConfigDict(extra="forbid", strict=True)

    new_accounts: Literal["open", "invitation", "closed"] = "open"
    maintenance: str = Field("", max_length=500)
    """What people read while BRAINS is closed to everyone but admins. Empty when it is open."""
    imports: bool = True
    exports: bool = True
    ai: bool = True
    """Off stops all AI at once, even an answer that is being written."""
    world: Literal["full", "light", "still"] = "full"


def now(db: Session) -> Switches:
    rows = db.execute(select(AppSetting.name, AppSetting.value))
    # A switch that a later version no longer has is passed over.
    return Switches(**{r.name: r.value for r in rows if r.name in Switches.model_fields})


def need(db: Session, feature: Literal["imports", "exports", "ai"]) -> None:
    if not getattr(now(db), feature):
        name = {"imports": "Bringing in documents", "exports": "Making Word and PDF files"}
        name["ai"] = "The AI"
        raise Problem(
            503,
            "switched_off",
            f"{name[feature]} is switched off for a short time",
            "Your work is safe.",
            "Try again later.",
        )
