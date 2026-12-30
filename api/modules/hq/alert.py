"""Emails the owner when something is wrong. Each problem once a day, however often it happens.

The API sends it itself. A job would wait in the very queue that may have stopped.
"""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import Text, func, select
from sqlalchemy.orm import Session

from core import mail
from core.database import transaction
from core.models import ErrorEvent, Job, User
from core.queue import count, forget
from core.settings import settings
from modules.hq import engine

log = logging.getLogger(__name__)

DAY = timedelta(days=1)
LATE = timedelta(hours=26)
"""A nightly backup may be a little late."""


@dataclass(frozen=True)
class Trouble:
    key: str
    words: str


def _times(number: int, one: str, many: str) -> str:
    return f"1 {one}" if number == 1 else f"{number} {many}"


def troubles(db: Session) -> list[Trouble]:
    """Holds names of our own code and jobs, and never a name, an address or words of a person."""
    now = func.now()
    found: list[Trouble] = []
    faults = db.execute(
        select(ErrorEvent.fingerprint, func.min(ErrorEvent.message, type_=Text), func.count())
        .where(ErrorEvent.created_at > now - DAY)
        .group_by(ErrorEvent.fingerprint)
    )
    for print_, message, times in faults:
        found.append(
            Trouble(f"fault:{print_}", f"Fault, {_times(times, 'time', 'times')}: {message}")
        )
    due = func.greatest(Job.created_at, Job.not_before)
    stuck = select(func.count()).where(Job.status == "queued", due < now - engine.STUCK)
    if waiting := db.scalar(stuck):
        words = _times(waiting, "job has", "jobs have")
        found.append(Trouble("stuck", f"{words} waited more than 15 minutes. Is a worker running?"))
    failed = db.execute(
        select(Job.kind, Job.error_type, func.count())
        .where(Job.status == "failed", Job.finished_at > now - DAY)
        # That one is an answer to the researcher, such as "This file is empty".
        .where(Job.error_type.is_distinct_from("CannotFinish"))
        .group_by(Job.kind, Job.error_type)
    )
    for kind, error, times in failed:
        words = f"{_times(times, 'job', 'jobs')} of the kind {kind} failed every try: {error}"
        found.append(Trouble(f"job:{kind}:{error}", words))
    if settings().secure:
        last = engine.last_backup(db)
        if not last or last < datetime.now(UTC) - LATE:
            found.append(Trouble("backup", "No backup was made in the last 26 hours."))
    return found


def _is_new(trouble: Trouble) -> bool:
    try:
        return count(f"alert:{trouble.key}", int(DAY.total_seconds())) == 1
    except Exception:
        log.exception("Could not see whether this was sent before")
        return True  # Better the same email every hour than none.


def tell_owner() -> int:
    """How many problems the email named. If it cannot be sent, the next hour tries again."""
    with transaction() as db:
        found = troubles(db)
        owner = db.scalar(select(User.email).where(User.is_owner, User.status == "active"))
    if not owner:
        return 0
    new = [t for t in found if _is_new(t)]
    if not new:
        return 0
    number = _times(len(new), "new problem", "new problems")
    lines = [
        f"BRAINS found {number}:",
        "",
        *(f"- {t.words}" for t in new),
        "",
        f"What to do is in HQ, Engine room: {settings().web_address}/admin/engine",
        "Each problem is sent once a day.",
    ]
    try:
        mail.send(owner, f"BRAINS needs you: {number}", "\n".join(lines))
    except Exception:
        for trouble in new:
            try:
                forget(f"alert:{trouble.key}")
            except Exception:
                log.exception("Could not mark an alert as unsent")
        raise
    return len(new)
