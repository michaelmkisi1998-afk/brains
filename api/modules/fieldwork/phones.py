"""What a phone may do now. Four things can stop it, and each has its own rule.

stood down or cut off: no forms, but finished records arrive for 14 days, and are marked
banned:                nothing, until the ban is undone. The records stay on the phone
researcher banned:     the same for every phone of the study
maintenance:           forms and joining wait. Records always arrive
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from core import switches
from core.access import Database, FromPhone
from core.database import work_as
from core.models import User
from core.problems import Problem
from modules.fieldwork.limits import LATE
from modules.fieldwork.models import Operator
from modules.projects import service as projects

SAFE = "The records on this phone are safe. Do not remove the app."


@dataclass(frozen=True)
class OnPhone:
    operator: Operator
    device: UUID
    study: str
    stopped_at: datetime | None
    """The operator was stood down, or this phone was cut off, whichever came first."""

    @property
    def project(self) -> UUID:
        return self.operator.project_id

    @property
    def send_until(self) -> datetime | None:
        return self.stopped_at + LATE if self.stopped_at else None


def operator_of(db: Session, user: UUID) -> Operator | None:
    """Row security shows a person their own row before any study is chosen."""
    return db.scalar(select(Operator).where(Operator.user_id == user))


def study_open_to(db: Session, user: User, operator: Operator) -> str:
    """The name of the study. Refuses while the operator or the researcher is banned."""
    work_as(db, project=operator.project_id)
    if user.status != "active":
        raise Problem(403, "banned", "This account is banned", SAFE, "Contact BRAINS support.")
    project = projects.any_one(db, operator.project_id)
    owner = projects.owner_of(db, operator.project_id)
    theirs = db.scalar(select(User.status).where(User.id == owner)) if owner else None
    if not project or theirs != "active":
        raise Problem(403, "paused", "This project is paused", SAFE, "Ask the researcher.")
    return project.title


def on_phone(phone: FromPhone, db: Database) -> OnPhone:
    """The one way in for a phone. From here on, the database shows its study only."""
    operator = operator_of(db, phone.user.id)
    if not operator:
        raise RuntimeError("A phone without an operator")
    study = study_open_to(db, phone.user, operator)
    stops = [t for t in (operator.revoked_at, phone.device.revoked_at) if t]
    return OnPhone(operator, phone.device.id, study, min(stops, default=None))


def _may_send(phone: Annotated[OnPhone, Depends(on_phone)]) -> OnPhone:
    if phone.send_until and phone.send_until < datetime.now(UTC):
        raise Problem(
            *(403, "too_late", "This phone was stopped more than 14 days ago", SAFE),
            "Ask the researcher to bring you back.",
        )
    return phone


def _may_open(phone: Annotated[OnPhone, Depends(on_phone)], db: Database) -> OnPhone:
    if phone.stopped_at:
        raise Problem(
            *(403, "stopped", "This phone gets no more forms", "Send the records that are on it."),
            "Ask the researcher if this is a mistake.",
        )
    not_closed(db)
    return phone


def not_closed(db: Session) -> None:
    if message := switches.now(db).maintenance:
        raise Problem(503, "maintenance", "BRAINS is closed for a short time", message, wait=300)


AnyPhone = Annotated[OnPhone, Depends(on_phone)]
SendingPhone = Annotated[OnPhone, Depends(_may_send)]
OpeningPhone = Annotated[OnPhone, Depends(_may_open)]
