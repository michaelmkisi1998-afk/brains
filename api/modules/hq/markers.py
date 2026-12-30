"""What happened to accounts, kept outside the database for 60 days.

A backup forgets what came after it. After a restore, "python -m modules.hq.replay" reads these, so
that deleted people do not come back and bans hold. A marker is an empty file whose name holds the
time, what happened and the account's ID. No name, email or reason.

Whoever holds the key for files can write such a name too. So nothing here is believed further than
it must be: the store's own clock is compared with the name, and replay.py deletes only an account
that was already removed for 30 days.
"""

import re
from datetime import UTC, datetime, timedelta
from typing import Literal, NamedTuple, get_args
from uuid import UUID

from sqlalchemy.orm import Session

from core import jobs, store
from core.models import Job

KIND = "account_marker"
PLACE = "account-log/"
"""scripts/r2/ keeps these for 60 days, longer than any backup."""
TIME = "%Y-%m-%dT%H%M%S.%fZ"
Action = Literal["banned", "ban_undone", "removed", "remove_undone", "admin_ended", "deleted"]
LATE = timedelta(minutes=5)
"""A marker is written within seconds, or later if its job had to wait for the file store."""


class Marker(NamedTuple):
    at: datetime
    action: Action
    user: UUID
    saved: datetime
    """By the clock of the store, which nobody with a key can set."""

    @property
    def late(self) -> bool:
        return self.saved - self.at > LATE


SHAPE = re.compile(
    rf"{PLACE}(\d{{4}}-\d\d-\d\dT\d{{6}}\.\d{{6}}Z)-({'|'.join(get_args(Action))})-([0-9a-f-]{{36}})"
)


def _name(action: Action, user: UUID) -> str:
    return f"{PLACE}{datetime.now(UTC).strftime(TIME)}-{action}-{user}"


def keep(db: Session, action: Action, user: UUID) -> None:
    """Through a job, so that a ban works at once even if the file store does not.

    The job is saved together with the ban, tries again, and the owner is told if it never works.
    """
    jobs.start(db, KIND, {"name": _name(action, user)})


@jobs.handles(KIND)
def _write(job: Job) -> None:
    store.write_once(job.input["name"], b"")


def deleted(user: UUID) -> None:
    """At once. If it fails, the account is not deleted yet, and the next clean-up tries again."""
    store.write_once(_name("deleted", user), b"")


def since(start: datetime) -> tuple[list[Marker], list[str]]:
    """In the order in which they happened, and the names that cannot be right."""
    good: list[Marker] = []
    bad: list[str] = []
    for name, saved in store.names(PLACE, f"{PLACE}{start.strftime(TIME)}").items():
        marker = _read(name, saved)
        if marker:
            good.append(marker)
        else:
            bad.append(name)
    return good, bad


def _read(name: str, saved: datetime) -> Marker | None:
    found = SHAPE.fullmatch(name)
    if not found:
        return None
    try:
        at = datetime.strptime(found[1], TIME).replace(tzinfo=UTC)
        marker = Marker(at, found[2], UUID(found[3]), saved)  # pyright: ignore[reportArgumentType]
    except ValueError:
        return None
    # Nothing is written down before it happens. A deletion writes its own, at once and not by a
    # job, so it is never late either.
    early = at > datetime.now(UTC) or at - saved > LATE
    return None if early or (marker.action == "deleted" and marker.late) else marker
