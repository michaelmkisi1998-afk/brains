"""Sign-up, email checks, sign-in and password resets.

No answer here reveals whether an email address has an account.
"""

from base64 import b64decode, b64encode
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from core import jobs, login_records, mail
from core.account_schemas import SignUp
from core.activity import write_down
from core.database import new_id, transaction
from core.login_records import Visitor
from core.models import Job, OneTimeToken, SignIn, User
from core.problems import Problem
from core.queue import count
from core.security import (
    decrypt,
    encrypt,
    fingerprint,
    hash_password,
    hash_token,
    new_token,
    password_matches,
    weakness,
)
from core.settings import settings

SESSION = timedelta(days=30)
HALFWAY = timedelta(minutes=10)
"""How long a person with two-step sign-in has to enter the code after the password."""
LINK_LIFE = {"verify_email": timedelta(hours=24), "reset_password": timedelta(hours=1)}
EMAILS_AN_HOUR = 5
EMAIL_JOB = b"account_email"


def sign_up(db: Session, body: SignUp) -> None:
    email = body.email.lower()
    if reason := weakness(body.password, email):
        raise Problem(422, "weak_password", "Choose a stronger password", reason)
    hashed = hash_password(body.password)  # Always done, so time reveals nothing.
    row = {"id": new_id(), "email": email, "password_hash": hashed}
    row |= {"full_name": body.full_name, "locale": body.locale}
    made = db.scalar(insert(User).values(row).on_conflict_do_nothing().returning(User.id))
    if made:
        write_down(db, "account.made", actor=made, target=("user", made))
    _email(db, email, "sign_up")


def _email(db: Session, email: str, why: str) -> None:
    """Always queues a job, and the job decides what to send, so every request looks the same."""
    # Encrypted, as the address may belong to someone who never joined BRAINS.
    hidden = b64encode(encrypt(email.encode(), EMAIL_JOB)).decode()
    jobs.start(
        db, "account_email", {"email": hidden, "why": why}, dedupe=f"{why}:{fingerprint(email)}"
    )


def ask_for_reset(db: Session, email: str) -> None:
    _email(db, email.lower(), "reset")


def ask_for_confirmation(db: Session, email: str) -> None:
    _email(db, email.lower(), "sign_up")


@jobs.handles("account_email")
def send_account_email(job: Job) -> None:
    why = job.input["why"]
    email = decrypt(b64decode(job.input["email"]), EMAIL_JOB).decode()
    with transaction() as db:
        user = db.scalar(select(User).where(User.email == email))
        if not user or user.status != "active":
            return
        purpose = "reset_password" if why == "reset" else "verify_email"
        # Counted apart, so a stranger's sign-ups cannot use up a person's password resets.
        if count(f"{why}:{fingerprint(email)}", 3600) > EMAILS_AN_HOUR:
            return
        confirmed = purpose == "verify_email" and user.email_verified_at
        link = None if confirmed else _link(db, user.id, purpose)
    mail.send(email, *_words(purpose, link))


def _link(db: Session, user: UUID, purpose: str) -> str:
    token = new_token()
    expires = datetime.now(UTC) + LINK_LIFE[purpose]
    db.add(
        OneTimeToken(
            user_id=user, purpose=purpose, token_hash=hash_token(token), expires_at=expires
        )
    )
    page = {"verify_email": "confirm-email", "reset_password": "reset-password"}[purpose]
    # After "#", so it is never sent to a server or written in a log.
    return f"{settings().web_address}/{page}#{token}"


def _words(purpose: str, link: str | None) -> tuple[str, str]:
    if purpose == "reset_password":
        return "Set a new BRAINS password", (
            "Someone asked to set a new password for this email address on BRAINS.\n\n"
            f"To set it, open this link within 1 hour:\n{link}\n\n"
            "If it was not you, ignore this email. Your password has not changed."
        )
    if link:
        return "Confirm your email for BRAINS", (
            "Someone made a BRAINS account with this email address.\n\n"
            f"If it was you, open this link within 24 hours:\n{link}\n\n"
            "If it was not you, ignore this email."
        )
    return "You already have a BRAINS account", (
        "Someone tried to make a BRAINS account with this email address, but you already have "
        f"one.\n\nTo sign in: {settings().web_address}/sign-in\n"
        f"If you forgot your password: {settings().web_address}/reset-password\n\n"
        "If it was not you, ignore this email."
    )


def _open_link(db: Session, token: str, purpose: str) -> tuple[OneTimeToken, User]:
    link = db.scalar(
        select(OneTimeToken).where(OneTimeToken.token_hash == hash_token(token)).with_for_update()
    )
    now = datetime.now(UTC)
    good = link and link.purpose == purpose and not link.used_at and link.expires_at > now
    user = db.get(User, link.user_id) if link and good else None
    if not link or not user or user.status != "active":
        raise Problem(
            410,
            "link_not_valid",
            "This link no longer works",
            "It was used already, or it is too old.",
            "Ask for a new one.",
        )
    return link, user


def confirm_email(db: Session, token: str, password: str, visitor: Visitor) -> tuple[str, User]:
    """The password is needed too. Otherwise a stranger could sign up with your address, and
    your click on the link would open the account for the stranger."""
    link, user = _open_link(db, token, "verify_email")
    assert user.email  # noqa: S101
    login_records.slow_down(db, visitor, email=user.email)
    if not password_matches(password, user.password_hash):
        login_records.record(db, visitor, "wrong_password", email=user.email, user=user.id)
        raise _wrong()
    link.used_at = datetime.now(UTC)
    user.email_verified_at = user.email_verified_at or datetime.now(UTC)
    write_down(db, "account.email_confirmed", actor=user.id, target=("user", user.id))
    return _open(db, user, visitor), user


def sign_in(db: Session, email: str, password: str, visitor: Visitor) -> tuple[str, User]:
    email = email.lower()
    login_records.slow_down(db, visitor, email=email)
    user = db.scalar(select(User).where(User.email == email))
    known = user.password_hash if user and user.status in ("active", "banned") else None
    if not password_matches(password, known) or not user:
        login_records.record(
            db, visitor, "wrong_password", email=email, user=user.id if user else None
        )
        raise _wrong()
    if user.status == "banned":
        login_records.record(db, visitor, "banned", email=email, user=user.id)
        raise Problem(403, "banned", "This account is banned", "Contact BRAINS support.", keep=True)
    if not user.email_verified_at:
        login_records.record(db, visitor, "not_verified", email=email, user=user.id)
        # The same answer and work as a wrong password. A stranger could sign up with someone's
        # address and then learn here whether it already had an account.
        raise _wrong()
    return _open(db, user, visitor), user


def _wrong() -> Problem:
    return Problem(
        401,
        "wrong_sign_in",
        "Access denied",
        "The email or password is not right, or the email is not confirmed yet.",
        "Try again, reset your password, or open the link we emailed you.",
        keep=True,
    )


def _open(db: Session, user: User, visitor: Visitor) -> str:
    """With two-step sign-in on, this session can only enter a code until one is right."""
    # A password reset, a ban or two-step sign-in may have been saved since the password was
    # checked. Locked, so that one still being saved is waited for.
    checked = user.password_hash
    db.flush()
    db.refresh(user, with_for_update=True)
    if (user.password_hash, user.status) != (checked, "active"):
        raise _wrong()
    token = new_token()
    halfway = user.totp_on_at is not None
    ends = datetime.now(UTC) + (HALFWAY if halfway else SESSION)
    row = SignIn(user_id=user.id, token_hash=hash_token(token), expires_at=ends)
    db.add(row)
    result = "right_password" if halfway else "signed_in"
    login_records.record(db, visitor, result, email=user.email, user=user.id)
    if halfway:
        return token
    write_down(db, "account.signed_in", actor=user.id, target=("session", row.id))
    return token


def reset_password(db: Session, token: str, password: str, visitor: Visitor) -> None:
    _, user = _open_link(db, token, "reset_password")
    assert user.email  # noqa: S101
    if reason := weakness(password, user.email):
        raise Problem(422, "weak_password", "Choose a stronger password", reason)
    user.password_hash = hash_password(password)
    # Opening the link proves that the address is theirs.
    user.email_verified_at = user.email_verified_at or datetime.now(UTC)
    others = update(OneTimeToken).where(OneTimeToken.user_id == user.id)
    db.execute(others.where(OneTimeToken.used_at.is_(None)).values(used_at=func.now()))
    sign_out_everywhere(db, user.id)
    login_records.record(db, visitor, "password_reset", email=user.email, user=user.id)
    write_down(db, "account.password_reset", actor=user.id, target=("user", user.id))


def finish_sign_in(db: Session, user: User, session: SignIn, visitor: Visitor) -> str:
    """The right code was entered after the password."""
    login_records.record(db, visitor, "signed_in", email=user.email, user=user.id)
    write_down(db, "account.signed_in", actor=user.id, target=("session", session.id))
    return renew(db, session)


def renew(db: Session, session: SignIn) -> str:
    """A new token for the same sign-in. The old one stops working."""
    token = new_token()
    session.token_hash = hash_token(token)
    session.expires_at = datetime.now(UTC) + SESSION
    return token


def sign_out(db: Session, session: SignIn) -> None:
    session.revoked_at = datetime.now(UTC)
    write_down(db, "account.signed_out", actor=session.user_id, target=("session", session.id))


def sign_out_everywhere(db: Session, user: UUID, *, but: UUID | None = None) -> None:
    values: dict[str, Any] = {"revoked_at": func.now()}
    theirs = update(SignIn).where(SignIn.user_id == user, SignIn.revoked_at.is_(None))
    db.execute((theirs.where(SignIn.id != but) if but else theirs).values(values))
    write_down(db, "account.signed_out_everywhere", actor=user, target=("user", user))
