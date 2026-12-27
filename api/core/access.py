"""Who is asking. Every route uses exactly one of these checks, or is listed as public."""

import secrets
from collections.abc import Generator
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, Header, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from core import two_step
from core.database import transaction, work_as
from core.login_records import Visitor
from core.models import SignIn, User
from core.problems import Problem
from core.requests import client_address
from core.security import hash_token
from core.settings import settings


def _open_database() -> Generator[Session]:
    with transaction() as db:
        yield db


# "function" saves before the answer is sent, so nobody is told "done" too early.
Database = Annotated[Session, Depends(_open_database, scope="function")]


def _visitor(request: Request) -> Visitor:
    return Visitor(client_address(request), request.headers.get("user-agent"))


FromVisitor = Annotated[Visitor, Depends(_visitor)]


@dataclass(frozen=True)
class Person:
    user: User
    session: SignIn


def cookie_name() -> str:
    # The browser accepts "__Host-" only over HTTPS and only from this exact site.
    return "__Host-brains" if settings().secure else "brains"


def give_cookie(response: Response, token: str, days: int) -> None:
    response.set_cookie(
        cookie_name(),
        token,
        max_age=days * 86400,
        path="/",
        secure=settings().secure,
        httponly=True,
        samesite="lax",
    )


def signed_in(request: Request, db: Database) -> Person:
    token = request.cookies.get(cookie_name(), "")
    found = db.execute(
        select(User, SignIn)
        .join(SignIn, SignIn.user_id == User.id)
        .where(SignIn.token_hash == hash_token(token), SignIn.revoked_at.is_(None))
        .where(SignIn.expires_at > datetime.now(UTC), User.status == "active")
    ).one_or_none()
    if not found:
        raise Problem(401, "signed_out", "You are signed out", action="Sign in again.")
    person = Person(found[0], found[1])
    work_as(db, user=person.user.id)
    return person


SignedIn = Annotated[Person, Depends(signed_in)]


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


def from_schedule(x_schedule_secret: Annotated[str, Header()] = "") -> None:
    expected = settings().schedule_secret.get_secret_value().encode()
    if not expected or not secrets.compare_digest(x_schedule_secret.encode(), expected):
        raise Problem(404, "not_found", "Not found")
