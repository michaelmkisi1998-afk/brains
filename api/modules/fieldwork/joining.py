"""A code from the researcher becomes a token on one phone.

The answer can be lost on the way. So the phone first makes and saves a secret of its own, and the
token is worked out from the code and that secret. The same phone that asks again gets the same
token and stays one phone. Anyone else with the used code gets what a wrong code gets.
"""

import secrets
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from core.access import PHONE_SESSION
from core.activity import write_down
from core.database import new_id, work_as
from core.login_records import Visitor
from core.models import Device, OneTimeToken, SignIn, User
from core.problems import Problem
from core.queue import count
from core.security import fingerprint, hash_token, token_for
from modules.fieldwork.limits import CODE_LENGTH, CODE_LETTERS, CODE_LIFE, WRONG_CODES_AN_HOUR
from modules.fieldwork.models import Operator
from modules.fieldwork.phones import not_closed, operator_of, study_open_to
from modules.fieldwork.schemas import JoinCode
from modules.fieldwork.sync_schemas import Join, Joined

PURPOSE = "join_phone"


def _hidden(code: str) -> str:
    """With our key, because a code is short enough to be guessed from a plain hash."""
    plain = "".join(c for c in code.upper() if c not in " -")
    return fingerprint(f"{PURPOSE}:{plain}")


def make_code(db: Session, operator: Operator) -> JoinCode:
    end_codes(db, operator.user_id)
    code = "".join(secrets.choice(CODE_LETTERS) for _ in range(CODE_LENGTH))
    expires = datetime.now(UTC) + CODE_LIFE
    hidden = bytes.fromhex(_hidden(code))
    db.add(
        OneTimeToken(
            user_id=operator.user_id, purpose=PURPOSE, token_hash=hidden, expires_at=expires
        )
    )
    half = CODE_LENGTH // 2
    return JoinCode(code=f"{code[:half]}-{code[half:]}", expires_at=expires)


def end_codes(db: Session, user: UUID) -> None:
    theirs = update(OneTimeToken).where(OneTimeToken.user_id == user)
    theirs = theirs.where(OneTimeToken.purpose == PURPOSE, OneTimeToken.used_at.is_(None))
    db.execute(theirs.values(used_at=func.now()))


def _wrong() -> Problem:
    """The same for a wrong, a used and an old code, so that a guess teaches nothing."""
    return Problem(
        *(410, "code_not_valid", "This code does not work"),
        "It is wrong, it was used already, or it is too old.",
        "Check it, or ask the researcher for a new one.",
    )


def join(db: Session, body: Join, visitor: Visitor) -> Joined:
    not_closed(db)
    # Counted before the check, so that many guesses sent together do not all pass as the first.
    tries = f"join:{visitor.place}"
    if count(tries, 3600) > WRONG_CODES_AN_HOUR:
        raise Problem(429, "too_many_tries", "Too many tries", "Wait an hour.", wait=3600)
    joined = _join(db, body)
    count(tries, 3600, -1)
    return joined


def _join(db: Session, body: Join) -> Joined:
    hidden = _hidden(body.code)
    link = db.scalar(select(OneTimeToken).where(OneTimeToken.token_hash == bytes.fromhex(hidden)))
    if not link or link.purpose != PURPOSE:
        raise _wrong()
    # Locked in this order everywhere: the operator, the account, the code. A ban, which locks the
    # last two, is waited for here.
    work_as(db, user=link.user_id)
    lock = {"key_share": True}
    operator = operator_of(db, link.user_id)
    if operator:
        work_as(db, project=operator.project_id)
        db.refresh(operator, with_for_update=lock)
    user = db.get_one(User, link.user_id, with_for_update=lock, populate_existing=True)
    db.refresh(link, with_for_update=lock)
    token = token_for(f"{hidden}:{body.phone_secret}")
    device = db.scalar(
        select(Device)
        .join(SignIn, SignIn.device_id == Device.id)
        .where(SignIn.token_hash == hash_token(token), SignIn.expires_at > func.now())
    )
    fresh = not link.used_at and link.expires_at > datetime.now(UTC)
    if not operator or operator.revoked_at or (device.revoked_at if device else not fresh):
        raise _wrong()
    study = study_open_to(db, user, operator)
    if not device:
        _add_phone(db, body, operator, token)
        link.used_at = func.now()
    name = operator.display_name
    return Joined(token=token, operator_id=operator.id, operator_name=name, study=study)


def _add_phone(db: Session, body: Join, operator: Operator, token: str) -> None:
    device = Device(id=new_id(), user_id=operator.user_id, platform=body.platform)
    device.app_version = body.app_version
    db.add(device)
    db.flush()
    db.add(
        SignIn(
            user_id=operator.user_id,
            device_id=device.id,
            token_hash=hash_token(token),
            expires_at=datetime.now(UTC) + PHONE_SESSION,
        )
    )
    if not operator.joined_at:
        operator.joined_at = func.now()
    write_down(
        db,
        "operator.phone_joined",
        actor=operator.user_id,
        project=operator.project_id,
        target=("device", device.id),
    )
