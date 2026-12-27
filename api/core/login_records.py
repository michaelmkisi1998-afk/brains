"""Every try to sign in, and the waiting time after too many wrong ones."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from core.models import LoginEvent
from core.problems import Problem
from core.requests import request_id

FREE_TRIES = 5
LOCK_AFTER = 10
LOCK = timedelta(minutes=15)
REMEMBER = timedelta(hours=24)
ADDRESS_LIMIT = 100
"""High, because a whole computer lab can share one internet address."""


@dataclass(frozen=True)
class Visitor:
    address: str | None
    user_agent: str | None


def record(
    db: Session,
    visitor: Visitor,
    result: str,
    *,
    email: str | None = None,
    user: UUID | None = None,
) -> None:
    db.add(
        LoginEvent(
            user_id=user,
            typed_email=email,
            result=result,
            address=visitor.address,
            user_agent=(visitor.user_agent or "")[:300] or None,
            request_id=request_id.get(),
        )
    )
    db.flush()


def waiting_time(failures: int) -> timedelta:
    """Nothing for the first tries, then 5, 10, 20, 40 and 80 seconds, then a lock."""
    if failures < FREE_TRIES:
        return timedelta(0)
    if failures >= LOCK_AFTER:
        return LOCK
    return timedelta(seconds=5 * 2 ** (failures - FREE_TRIES))


def slow_down(db: Session, visitor: Visitor, *, email: str) -> None:
    """Refuse a try that comes too soon. Works the same for an email with no account."""
    _one_at_a_time(db, f"sign-in:{email}")
    good = ("signed_in", "password_reset")
    failures, latest, now = _failures(db, LoginEvent.typed_email == email, "wrong_password", good)
    if latest and (left := latest + waiting_time(failures) - now) > timedelta(0):
        record(db, visitor, "slowed_down", email=email)
        raise _too_many(left)
    if visitor.address:
        recent = db.scalar(
            select(func.count())
            .where(LoginEvent.address == visitor.address, LoginEvent.result == "wrong_password")
            .where(LoginEvent.created_at > now - LOCK)
        )
        if (recent or 0) >= ADDRESS_LIMIT:
            record(db, visitor, "slowed_down", email=email)
            raise _too_many(LOCK)


def slow_down_codes(db: Session, user: UUID) -> None:
    _one_at_a_time(db, f"code:{user}")
    good = ("right_code",)
    failures, latest, now = _failures(db, LoginEvent.user_id == user, "wrong_code", good)
    if latest and (left := latest + waiting_time(failures) - now) > timedelta(0):
        raise _too_many(left)


def _failures(
    db: Session, whose: object, bad: str, good: tuple[str, ...]
) -> tuple[int, datetime | None, datetime]:
    """How many wrong tries since the last right one, when the last was, and the time now."""
    now = db.scalar(select(func.clock_timestamp()))
    assert now is not None  # noqa: S101
    since = (
        select(func.max(LoginEvent.created_at))
        .where(whose, LoginEvent.result.in_(good))  # type: ignore[arg-type]
        .scalar_subquery()
    )
    count, latest = db.execute(
        select(func.count(), func.max(LoginEvent.created_at))
        .where(whose, LoginEvent.result == bad)  # type: ignore[arg-type]
        .where(LoginEvent.created_at > func.coalesce(since, now - REMEMBER))
        .where(LoginEvent.created_at > now - REMEMBER)
    ).one()
    return count, latest, now


def _one_at_a_time(db: Session, name: str) -> None:
    # Many guesses sent together would otherwise all be counted as the first one.
    number = int.from_bytes(sha256(name.encode()).digest()[:8], signed=True)
    if not db.scalar(text("SELECT pg_try_advisory_xact_lock(:n)"), {"n": number}):
        raise _too_many(timedelta(seconds=2))


def _too_many(left: timedelta) -> Problem:
    seconds = max(1, round(left.total_seconds()))
    wait = f"{seconds} seconds" if seconds < 90 else f"{round(seconds / 60)} minutes"
    return Problem(
        429,
        "too_many_tries",
        "Too many tries",
        f"Wait {wait}, then try again.",
        "If you forgot your password, you can set a new one.",
        wait=seconds,
        keep=True,
    )
