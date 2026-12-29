"""Every try to sign in, and the waiting time after too many wrong ones."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256
from uuid import UUID

from sqlalchemy import ColumnElement, func, select, text
from sqlalchemy.orm import Session

from core.models import LoginEvent
from core.problems import Problem
from core.requests import request_id

FREE_TRIES = 5
LOCK_AFTER = 10
FIRST_WAIT = 5
LOCK = timedelta(minutes=15)
REMEMBER = timedelta(hours=24)
ADDRESS_LIMIT = 100
"""High, because a whole computer lab can share one internet address."""
IPV6_NETWORK = len("2001:0db8:0000:0001:")
ACCOUNT_LIMIT = 50
"""Wrong tries on one account from everywhere together, so guessing from many places also stops."""
WRONG = ("wrong_password", "not_verified")
"""Counted alike. Otherwise the waiting time would show which addresses have an account."""


@dataclass(frozen=True)
class Visitor:
    address: str | None
    user_agent: str | None
    device: bytes | None = None
    """A hash of the random number that this browser keeps."""

    @property
    def place(self) -> str | None:
        """The address, or the network for IPv6, where one home has countless addresses."""
        if self.address and ":" in self.address:
            return self.address[:IPV6_NETWORK]
        return self.address


def _same_place(visitor: Visitor) -> ColumnElement[bool]:
    if visitor.place and visitor.place != visitor.address:
        return LoginEvent.address.startswith(visitor.place, autoescape=True)
    return LoginEvent.address.is_not_distinct_from(visitor.address)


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
            device_hash=visitor.device,
        )
    )
    db.flush()


def waiting_time(failures: int) -> timedelta:
    """Nothing for the first tries, then 5, 10, 20, 40 and 80 seconds, then a lock."""
    if failures < FREE_TRIES:
        return timedelta(0)
    if failures >= LOCK_AFTER:
        return LOCK
    return timedelta(seconds=FIRST_WAIT * 2 ** (failures - FREE_TRIES))


def slow_down(db: Session, visitor: Visitor, *, email: str) -> None:
    """Refuse a try that comes too soon. Works the same for an email with no account.

    Tries are counted for each email and place together, so a stranger elsewhere cannot keep
    the real person out by typing wrong passwords.
    """
    _one_at_a_time(db, f"sign-in:{email}:{visitor.place}")
    whose = LoginEvent.typed_email == email
    here = _same_place(visitor)
    good = ("signed_in", "right_password", "password_reset")
    if (left := _left(db, whose, WRONG, good, here, f"sign-in:{email}")) > timedelta(0):
        _record_wait(db, visitor, email, whose, here)
        raise _too_many(left)
    if visitor.address:
        recent = db.scalar(
            select(func.count())
            .where(here, LoginEvent.result.in_(WRONG))
            .where(LoginEvent.created_at > func.now() - LOCK)
        )
        if (recent or 0) >= ADDRESS_LIMIT:
            _record_wait(db, visitor, email, here)
            raise _too_many(LOCK)


def _record_wait(db: Session, visitor: Visitor, email: str, *same: ColumnElement[bool]) -> None:
    """Once for each lock, so that refused tries cannot fill the login records."""
    recent = (LoginEvent.result == "slowed_down", LoginEvent.created_at > func.now() - LOCK)
    if db.scalar(select(LoginEvent.id).where(*same, *recent).limit(1)) is None:
        record(db, visitor, "slowed_down", email=email)


def record_banned(db: Session, visitor: Visitor, email: str, user: UUID) -> None:
    """Once in a while for each place, so that a banned person cannot fill the login records."""
    here = (LoginEvent.user_id == user, _same_place(visitor), LoginEvent.result == "banned")
    recent = LoginEvent.created_at > func.now() - LOCK
    if db.scalar(select(LoginEvent.id).where(*here, recent).limit(1)) is None:
        record(db, visitor, "banned", email=email, user=user)


def _left(
    db: Session,
    whose: ColumnElement[bool],
    bad: tuple[str, ...],
    good: tuple[str, ...],
    here: ColumnElement[bool],
    account: str,
) -> timedelta:
    """How much longer this person must wait before trying again from this place."""
    failures, latest, now = _failures(db, whose, bad, good, here)
    wait = waiting_time(failures)
    if not _been_here(db, whose, here):
        # Tries sent together from many places would otherwise all fit under the limit.
        _one_at_a_time(db, account)
        everywhere, last, _ = _failures(db, whose, bad, good)
        if everywhere >= ACCOUNT_LIMIT:
            latest, wait = last, LOCK
    return latest + wait - now if latest else timedelta(0)


def _been_here(db: Session, whose: ColumnElement[bool], here: ColumnElement[bool]) -> bool:
    """Whether this person has signed in from this place in the last 30 days."""
    recent = LoginEvent.created_at > func.now() - timedelta(days=30)
    query = select(LoginEvent.id).where(whose, here, recent, LoginEvent.result == "signed_in")
    return db.scalar(query.limit(1)) is not None


def slow_down_codes(db: Session, visitor: Visitor, user: UUID) -> None:
    """By place too. Otherwise a thief with the password could keep the real person out."""
    _one_at_a_time(db, f"code:{user}:{visitor.place}")
    here = _same_place(visitor)
    whose = LoginEvent.user_id == user
    if (
        left := _left(db, whose, ("wrong_code",), ("right_code",), here, f"code:{user}")
    ) > timedelta(0):
        raise _too_many(left)


def _failures(
    db: Session,
    whose: ColumnElement[bool],
    bad: tuple[str, ...],
    good: tuple[str, ...],
    *only: ColumnElement[bool],
) -> tuple[int, datetime | None, datetime]:
    """How many wrong tries since the last right one, when the last was, and the time now."""
    now = db.scalar(select(func.clock_timestamp()))
    assert now is not None  # noqa: S101
    since = (
        select(func.max(LoginEvent.created_at))
        # Only from the places being counted. Otherwise a stranger's wait would end early when the
        # real person signs in, and so show that the account exists.
        .where(whose, *only, LoginEvent.result.in_(good))
        .scalar_subquery()
    )
    count, latest = db.execute(
        select(func.count(), func.max(LoginEvent.created_at))
        .where(whose, *only, LoginEvent.result.in_(bad))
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
