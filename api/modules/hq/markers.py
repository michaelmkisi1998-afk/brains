"""What happened to accounts, kept outside the database for 60 days.

A backup forgets what came after it. After a restore, "python -m modules.hq.replay" reads these, so
that deleted people do not come back and bans hold. A marker is an empty file whose name holds the
time, what happened and the account's ID. No name, email or reason.
"""

import re
from datetime import UTC, datetime
from typing import Literal, get_args
from uuid import UUID

from sqlalchemy.orm import Session

from core import jobs, store
from core.models import Job

KIND = "account_marker"
PLACE = "account-log/"
"""scripts/r2/ keeps these for 60 days, longer than any backup."""
TIME = "%Y-%m-%dT%H%M%S.%fZ"
Action = Literal["banned", "ban_undone", "removed", "remove_undone", "admin_ended", "deleted"]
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


def since(start: datetime) -> tuple[list[tuple[datetime, Action, UUID]], list[str]]:
    """In the order in which they happened, and the names that cannot be right."""
    good: list[tuple[datetime, Action, UUID]] = []
    bad: list[str] = []
    for name in store.names(PLACE, f"{PLACE}{start.strftime(TIME)}"):
        try:
            found = SHAPE.fullmatch(name)
            if not found:
                raise ValueError
            at = datetime.strptime(found[1], TIME).replace(tzinfo=UTC)
            if at > datetime.now(UTC):
                raise ValueError
            good.append((at, found[2], UUID(found[3])))  # pyright: ignore[reportArgumentType]
        except ValueError:
            bad.append(name)
    return good, bad
