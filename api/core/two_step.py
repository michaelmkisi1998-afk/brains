"""Codes from a phone app, and printed recovery codes for a lost phone."""

import secrets
from datetime import UTC, datetime, timedelta

from pyotp import random_base32
from pyotp.totp import TOTP
from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from core import accounts, login_records
from core.account_schemas import TwoStepStart
from core.activity import write_down
from core.login_records import Visitor
from core.models import RecoveryCode, SignIn, User
from core.problems import Problem
from core.security import decrypt, encrypt, hash_token, password_matches

HQ_STAYS_OPEN = timedelta(minutes=30)
RECOVERY_CODES = 10
LETTERS = "abcdefghjkmnpqrstuvwxyz23456789"  # Without letters that look alike on paper.


def begin(db: Session, user: User, password: str, visitor: Visitor) -> TwoStepStart:
    """Makes a new secret. Nothing is switched on until a code from it is entered."""
    assert user.email  # noqa: S101
    login_records.slow_down(db, visitor, email=user.email)
    if not password_matches(password, user.password_hash):
        login_records.record(db, visitor, "wrong_password", email=user.email, user=user.id)
        raise Problem(401, "wrong_password", "The password is not right", keep=True)
    # Read again and locked. Otherwise someone with the password could replace the phone while
    # the real person is turning this on.
    db.refresh(user, with_for_update=True)
    if user.totp_on_at:
        raise Problem(409, "already_on", "Two-step sign-in is already on")
    secret = random_base32()
    user.totp_secret_enc = encrypt(secret.encode(), user.id.bytes)
    address = TOTP(secret).provisioning_uri(name=user.email, issuer_name="BRAINS")
    return TwoStepStart(secret=secret, address=address)


def turn_on(db: Session, user: User, session: SignIn, code: str, visitor: Visitor) -> list[str]:
    db.refresh(user, with_for_update=True)
    if user.totp_on_at or not user.totp_secret_enc:
        raise Problem(409, "not_started", "Start two-step sign-in first")
    _check(db, user, code, visitor, recovery=False)
    accounts.sign_out_everywhere(db, user.id, but=session.id)  # They never gave a code.
    user.totp_on_at = session.two_step_at = datetime.now(UTC)
    write_down(db, "account.two_step_on", actor=user.id, target=("user", user.id))
    return _new_codes(db, user)


def replace_codes(db: Session, user: User, code: str, visitor: Visitor) -> list[str]:
    """Ends the old recovery codes. Only the phone may ask: one stolen code must not give ten."""
    if not user.totp_on_at:
        raise Problem(409, "two_step_off", "Turn on two-step sign-in first")
    _check(db, user, code, visitor, recovery=False)
    write_down(db, "account.recovery_codes_replaced", actor=user.id, target=("user", user.id))
    return _new_codes(db, user)


def _new_codes(db: Session, user: User) -> list[str]:
    codes = ["-".join(_letters(5) for _ in range(2)) for _ in range(RECOVERY_CODES)]
    db.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user.id))
    db.add_all(RecoveryCode(user_id=user.id, code_hash=hash_token(c)) for c in codes)
    return codes


def _letters(count: int) -> str:
    return "".join(secrets.choice(LETTERS) for _ in range(count))


def enter(db: Session, user: User, session: SignIn, code: str, visitor: Visitor) -> None:
    if not user.totp_on_at:
        raise Problem(409, "two_step_off", "Turn on two-step sign-in first")
    _check(db, user, code, visitor, recovery=True)
    session.two_step_at = datetime.now(UTC)


def _check(db: Session, user: User, code: str, visitor: Visitor, *, recovery: bool) -> None:
    login_records.slow_down_codes(db, visitor, user.id)
    # Locked, because another request may be using this same code.
    db.refresh(user, with_for_update=True)
    plain = code.replace(" ", "").lower()
    if (step := _step(user, plain)) is not None:
        user.totp_last_step = step
    elif not (recovery and _use_recovery_code(db, user, plain)):
        login_records.record(db, visitor, "wrong_code", email=user.email, user=user.id)
        raise Problem(
            401,
            "wrong_code",
            "That code is not right",
            "Codes change every 30 seconds, and each works once.",
            "Enter the newest code from your phone.",
            keep=True,
        )
    login_records.record(db, visitor, "right_code", email=user.email, user=user.id)


def _step(user: User, code: str) -> int | None:
    """The time step this code belongs to, if it is right and has not been used."""
    assert user.totp_secret_enc  # noqa: S101
    totp = TOTP(decrypt(user.totp_secret_enc, user.id.bytes).decode())
    now = int(datetime.now(UTC).timestamp()) // 30
    for step in (now, now - 1, now + 1):
        if secrets.compare_digest(totp.generate_otp(step).encode(), code.encode()):
            return step if step > (user.totp_last_step or 0) else None
    return None


def _use_recovery_code(db: Session, user: User, code: str) -> bool:
    used = db.scalar(
        update(RecoveryCode)
        .where(RecoveryCode.user_id == user.id, RecoveryCode.code_hash == hash_token(code))
        .where(RecoveryCode.used_at.is_(None))
        .values(used_at=datetime.now(UTC))
        .returning(RecoveryCode.id)
    )
    if used:
        write_down(db, "account.recovery_code_used", actor=user.id, target=("user", user.id))
    return used is not None


def is_fresh(session: SignIn) -> bool:
    made = session.two_step_at
    return made is not None and made > datetime.now(UTC) - HQ_STAYS_OPEN
