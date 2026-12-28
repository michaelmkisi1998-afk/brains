"""Every try to sign in, newest first."""

from typing import Literal
from uuid import UUID

from sqlalchemy import exists, func, or_, select, tuple_
from sqlalchemy.orm import Session

from core.models import LoginEvent, SignIn, User
from modules.hq.people import like, page
from modules.hq.schemas import LoginRecord, LoginRecords

Which = Literal["all", "failed", "now"]
FAILED = ("wrong_password", "wrong_code", "not_verified", "slowed_down", "banned")


def every(
    db: Session, typed: str, which: Which, person: UUID | None, cursor: UUID | None, limit: int
) -> LoginRecords:
    query = (
        select(LoginEvent, User.full_name)
        .join(User, User.id == LoginEvent.user_id, isouter=True)
        .order_by(LoginEvent.created_at.desc(), LoginEvent.id.desc())
    )
    if person:
        query = query.where(LoginEvent.user_id == person)
    if typed.strip():
        words = like(typed.strip())
        query = query.where(or_(LoginEvent.typed_email.ilike(words), User.full_name.ilike(words)))
    if which == "failed":
        query = query.where(LoginEvent.result.in_(FAILED))
    if which == "now":
        still = exists().where(
            SignIn.user_id == LoginEvent.user_id,
            SignIn.revoked_at.is_(None),
            SignIn.expires_at > func.now(),
        )
        query = query.where(LoginEvent.result == "signed_in", still)
    if cursor and (last := db.get(LoginEvent, cursor)):
        place = tuple_(LoginEvent.created_at, LoginEvent.id)
        query = query.where(place < (last.created_at, last.id))
    rows, more = page(db, query, limit)
    items = [
        LoginRecord(
            id=row.id,
            created_at=row.created_at,
            user_id=row.user_id,
            typed_email=row.typed_email,
            full_name=name,
            result=row.result,
            address=row.address,
            user_agent=row.user_agent,
        )
        for row, name in rows
    ]
    return LoginRecords(items=items, next=items[-1].id if more else None)
