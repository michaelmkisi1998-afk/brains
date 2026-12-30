"""Switches, invitations, tips, announcements and requests for help."""

from decimal import Decimal
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ai import budget
from core import switches
from core.database import new_id
from core.models import Announcement, AppSetting, Invitation, SupportRequest, Tip, User
from core.problems import Problem, not_found
from core.queue import count
from core.switches import Switches
from modules.hq import book
from modules.hq.schemas import AiLimit, RequestShown, TipText

REQUESTS_A_DAY = 10


def turn(db: Session, owner: User, name: str, value: str | bool) -> Switches:
    old = switches.now(db)
    if name not in Switches.model_fields:
        raise not_found()
    try:
        new = Switches.model_validate(old.model_dump() | {name: value})
    except ValidationError as error:
        raise Problem(422, "not_valid", "This switch has no such position") from error
    row = {"id": new_id(), "name": name, "value": value, "changed_by": owner.id}
    kept = insert(AppSetting).values(row)
    db.execute(
        kept.on_conflict_do_update(
            index_elements=[AppSetting.name],
            set_={"value": kept.excluded.value, "changed_by": kept.excluded.changed_by},
        )
    )
    book.write(db, owner, f"switch.{name}", getattr(old, name), value)
    return new


def limit_ai(db: Session, owner: User, body: AiLimit) -> None:
    old = budget.limit(db, body.scope)
    budget.set_limit(db, body.scope, None, Decimal(str(round(body.usd, 2))))
    book.write(db, owner, f"ai_limit.{body.scope}", float(old), round(body.usd, 2))


def invited(db: Session) -> list[Invitation]:
    return list(db.scalars(select(Invitation).order_by(Invitation.created_at.desc()).limit(500)))


def invite(db: Session, admin: User, email: str) -> None:
    row = {"id": new_id(), "email": email.lower(), "invited_by": admin.id}
    made = insert(Invitation).values(row).on_conflict_do_nothing().returning(Invitation.id)
    if id := db.scalar(made):  # The address itself stays out of the log.
        book.write(db, admin, "invited", None, None, ("invitation", id))


def take_back(db: Session, admin: User, id: UUID) -> None:
    gone = delete(Invitation).where(Invitation.id == id).returning(Invitation.id)
    if not db.scalar(gone):
        raise not_found()
    book.write(db, admin, "invitation_taken_back", None, None, ("invitation", id))


def tips(db: Session, *, only_on: bool = False) -> list[Tip]:
    query = select(Tip).order_by(Tip.position, Tip.id)
    return list(db.scalars(query.where(Tip.is_on) if only_on else query))


def _as_logged(tip: Tip) -> dict[str, object]:
    return {name: getattr(tip, name) for name in ("text_en", "text_sw", "position", "is_on")}


def add_tip(db: Session, admin: User, body: TipText) -> None:
    tip = Tip(id=new_id(), **body.model_dump())
    db.add(tip)
    db.flush()
    book.write(db, admin, "tip_added", None, _as_logged(tip), ("tip", tip.id))


def change_tip(db: Session, admin: User, id: UUID, body: TipText) -> None:
    tip = db.get(Tip, id, with_for_update=True)
    if not tip:
        raise not_found()
    old = _as_logged(tip)
    for name, value in body.model_dump().items():
        setattr(tip, name, value)
    db.flush()
    if (new := _as_logged(tip)) != old:
        book.write(db, admin, "tip_changed", old, new, ("tip", id))


def drop_tip(db: Session, admin: User, id: UUID) -> None:
    tip = db.get(Tip, id, with_for_update=True)
    if not tip:
        raise not_found()
    book.write(db, admin, "tip_removed", _as_logged(tip), None, ("tip", id))
    db.delete(tip)
    db.flush()


def announcements(db: Session, *, only_now: bool = False) -> list[Announcement]:
    query = select(Announcement).order_by(Announcement.created_at.desc()).limit(50)
    return list(db.scalars(query.where(Announcement.ended_at.is_(None)) if only_now else query))


def announce(db: Session, admin: User, text: str) -> None:
    row = Announcement(id=new_id(), text=text, made_by=admin.id)
    db.add(row)
    db.flush()
    book.write(db, admin, "announced", None, text, ("announcement", row.id))


def end_announcement(db: Session, admin: User, id: UUID) -> None:
    done = update(Announcement).where(Announcement.id == id, Announcement.ended_at.is_(None))
    if not db.scalar(done.values(ended_at=func.now()).returning(Announcement.id)):
        raise not_found()
    book.write(db, admin, "announcement_ended", None, None, ("announcement", id))


def ask_for_help(db: Session, user: User, message: str) -> None:
    if count(f"support:{user.id}", 86400) > REQUESTS_A_DAY:
        raise Problem(
            429, "too_many_today", "That is too many for one day", "We will read what you sent."
        )
    db.add(SupportRequest(id=new_id(), user_id=user.id, message=message))
    db.flush()


def requests(
    db: Session, *, of: UUID | None = None, status: str | None = None
) -> list[RequestShown]:
    query = select(SupportRequest, User.full_name).join(User, User.id == SupportRequest.user_id)
    query = query.where(User.status == "active") if of is None else query.where(User.id == of)
    if status:
        query = query.where(SupportRequest.status == status)
    rows = db.execute(query.order_by(SupportRequest.created_at.desc()).limit(200))
    return [
        RequestShown.model_validate(row).model_copy(update={"full_name": name})
        for row, name in rows
    ]


def answer(db: Session, admin: User, id: UUID, text: str) -> None:
    """The researcher reads it under "My account". The words themselves stay out of the log."""
    row = db.get(SupportRequest, id, with_for_update=True)
    if not row:
        raise not_found()
    old, row.answer, row.status = row.status, text, "closed"
    db.flush()
    book.write(db, admin, "help_answered", old, "closed", ("support_request", id))
