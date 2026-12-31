"""Who is asking. Every route uses exactly one of these checks, or is listed as public."""

import secrets
from collections.abc import Generator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, Request, Response
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from core import switches, two_step
from core.database import after_commit, transaction, work_as
from core.login_records import Visitor
from core.models import Device, SignIn, User
from core.problems import Problem
from core.requests import client_address
from core.security import hash_token, new_token
from core.settings import settings

SEEN_EVERY = timedelta(minutes=2)
PHONE_SESSION = timedelta(days=400)
"""From the last time that the phone was seen. A phone can be away from any network for long, and
its records would be stuck if its token had ended."""


def open_database() -> Generator[Session]:
    with transaction() as db:
        yield db


# "function" saves before the answer is sent, so nobody is told "done" too early.
Database = Annotated[Session, Depends(open_database, scope="function")]


DEVICE_DAYS = 400  # The longest that browsers keep a cookie.


def _visitor(request: Request, response: Response) -> Visitor:
    """Each browser keeps a random number, so that one a banned person used is known again."""
    name = cookie_name() + "-device"
    device = request.cookies.get(name, "")
    if not 20 <= len(device) <= 100:
        device = new_token()
        give_cookie(response, device, DEVICE_DAYS, name)
        # A refusal is another response. Without this a banned person's browser never gets it.
        refusal = Response()
        give_cookie(refusal, device, DEVICE_DAYS, name)
        request.state.device_cookie = refusal.headers["set-cookie"]
    return Visitor(client_address(request), request.headers.get("user-agent"), hash_token(device))


FromVisitor = Annotated[Visitor, Depends(_visitor)]


@dataclass(frozen=True)
class Person:
    user: User
    session: SignIn


def cookie_name() -> str:
    # The browser accepts "__Host-" only over HTTPS and only from this exact site.
    return "__Host-brains" if settings().secure else "brains"


def give_cookie(response: Response, token: str, days: int, name: str = "") -> None:
    response.set_cookie(
        name or cookie_name(),
        token,
        max_age=days * 86400,
        path="/",
        secure=settings().secure,
        httponly=True,
        samesite="lax",
    )


def take_cookie(response: Response) -> None:
    # Browsers ignore this unless it matches how the cookie was given.
    give_cookie(response, "", 0)


def right_password(request: Request, db: Database) -> Person:
    """Only for entering a code and signing out. Everything else needs signed_in."""
    token = request.cookies.get(cookie_name(), "")
    found = db.execute(
        select(User, SignIn)
        .join(SignIn, SignIn.user_id == User.id)
        .where(SignIn.token_hash == hash_token(token), SignIn.revoked_at.is_(None))
        .where(SignIn.expires_at > datetime.now(UTC), User.status == "active")
        .where(SignIn.device_id.is_(None))  # A phone's token opens /sync only.
    ).one_or_none()
    if not found:
        raise _signed_out()
    return Person(found[0], found[1])


RightPassword = Annotated[Person, Depends(right_password)]


def _signed_out() -> Problem:
    return Problem(401, "signed_out", "You are signed out", action="Sign in again.")


def signed_in(person: RightPassword, db: Database) -> Person:
    """A person with two-step sign-in on is not signed in until they enter a code."""
    if person.user.totp_on_at and not person.session.two_step_at:
        raise _signed_out()
    if (message := switches.now(db).maintenance) and not person.user.is_admin:
        raise Problem(503, "maintenance", "BRAINS is closed for a short time", message, wait=300)
    work_as(db, user=person.user.id)
    if person.session.last_seen_at < datetime.now(UTC) - SEEN_EVERY:
        after_commit(db, lambda: _seen(person.session.id))
    return person


def _seen(session: UUID) -> None:
    """On its own, so that a slow request never makes a ban wait for its session."""
    with transaction() as db:
        db.execute(update(SignIn).where(SignIn.id == session).values(last_seen_at=func.now()))


SignedIn = Annotated[Person, Depends(signed_in)]


@dataclass(frozen=True)
class Phone:
    user: User
    device: Device


def from_phone(db: Database, authorization: Annotated[str, Header()] = "") -> Phone:
    """For /sync only. Not a cookie, so no website can use it in a person's name.

    A banned operator still has a token, because the records on the phone may be sent after the ban
    is undone. What the phone may do is decided in modules/fieldwork/phones.py.
    """
    how, _, token = authorization.partition(" ")
    found = db.execute(
        select(User, SignIn, Device)
        .join(SignIn, SignIn.user_id == User.id)
        .join(Device, Device.id == SignIn.device_id)
        .where(SignIn.token_hash == hash_token(token), SignIn.revoked_at.is_(None))
        .where(SignIn.expires_at > datetime.now(UTC), User.status != "closed")
    ).one_or_none()
    if how.lower() != "bearer" or not found:
        raise Problem(
            *(401, "phone_unknown", "This phone has not joined a study"),
            "The records on it are still there.",
            "Ask the researcher for a new code.",
        )
    user, session, device = found
    work_as(db, user=user.id)
    if device.last_seen_at < datetime.now(UTC) - SEEN_EVERY:
        after_commit(db, lambda: _phone_seen(session.id, device.id))
    return Phone(user, device)


def _phone_seen(session: UUID, device: UUID) -> None:
    now = {"last_seen_at": func.now()}
    with transaction() as db:
        later = now | {"expires_at": func.now() + PHONE_SESSION}
        db.execute(update(SignIn).where(SignIn.id == session).values(later))
        db.execute(update(Device).where(Device.id == device).values(now))


FromPhone = Annotated[Phone, Depends(from_phone)]


def in_hq(person: SignedIn) -> Person:
    """Hidden from everyone but admins. They also need a fresh two-step code."""
    if not person.user.is_admin:
        raise Problem(404, "not_found", "Not found")
    if not person.user.email_verified_at or not person.user.totp_on_at:
        raise Problem(403, "two_step_off", "Turn on two-step sign-in to open HQ")
    if not two_step.is_fresh(person.session):
        raise Problem(403, "code_needed", "Enter a new two-step code to open HQ")
    return person


InHq = Annotated[Person, Depends(in_hq)]


def as_owner(person: InHq) -> Person:
    if not person.user.is_owner:
        raise Problem(403, "owner_only", "Only the owner can do this")
    return person


AsOwner = Annotated[Person, Depends(as_owner)]


def from_schedule(x_schedule_secret: Annotated[str, Header()] = "") -> None:
    expected = settings().schedule_secret.get_secret_value().encode()
    if not expected or not secrets.compare_digest(x_schedule_secret.encode(), expected):
        raise Problem(404, "not_found", "Not found")
