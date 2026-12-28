"""Everyone with an account: finding them, banning, removing, and undoing both.

The database checks the same limits again (migration 0011).
"""

from datetime import timedelta
from uuid import UUID

from sqlalchemy import Row, Select, delete, func, or_, select, tuple_
from sqlalchemy.orm import Session

from core import accounts
from core.activity import write_down
from core.models import AdminReason, AuditEvent, BlockedDevice, LoginEvent, SignIn, User
from core.problems import Problem, not_found
from modules.hq.schemas import PersonLine, PersonShown

UNDO_FOR = timedelta(days=30)
PASSWORD_WAS_RIGHT = ("signed_in", "right_password", "right_code", "banned", "password_reset")
"""A wrong password may come from a stranger, whose device must not be blocked."""

_seen = select(func.max(SignIn.last_seen_at)).where(SignIn.user_id == User.id).scalar_subquery()


def like(typed: str) -> str:
    """Finds the letters themselves. "%" and "_" have no special meaning."""
    for sign in "\\%_":
        typed = typed.replace(sign, "\\" + sign)
    return f"%{typed}%"


def page[*Ts](db: Session, query: Select[*Ts], limit: int) -> tuple[list[Row[*Ts]], bool]:
    limit = min(max(limit, 1), 100)
    rows = list(db.execute(query.limit(limit + 1)))
    return rows[:limit], len(rows) > limit


def find(
    db: Session, typed: str, status: str | None, cursor: UUID | None, limit: int
) -> tuple[list[PersonLine], UUID | None]:
    query = select(User, _seen).order_by(User.created_at.desc(), User.id.desc())
    if typed.strip():
        words = like(typed.strip())
        query = query.where(or_(User.full_name.ilike(words), User.email.ilike(words)))
    query = query.where(User.status == status if status else User.status != "closed")
    if cursor and (last := db.get(User, cursor)):
        query = query.where(tuple_(User.created_at, User.id) < (last.created_at, last.id))
    rows, more = page(db, query, limit)
    items = [
        PersonLine.model_validate(user).model_copy(update={"last_seen_at": seen})
        for user, seen in rows
    ]
    return items, items[-1].id if more else None


def show(db: Session, id: UUID) -> PersonShown:
    user = db.get(User, id)
    if not user:
        raise not_found()
    now = select(func.count(), func.max(SignIn.last_seen_at)).where(SignIn.user_id == id)
    sessions = db.scalar(
        select(func.count()).where(
            SignIn.user_id == id, SignIn.revoked_at.is_(None), SignIn.expires_at > func.now()
        )
    )
    _, seen = db.execute(now).one()
    return PersonShown(
        **PersonLine.model_validate(user).model_dump(exclude={"last_seen_at"}),
        last_seen_at=seen,
        email_verified_at=user.email_verified_at,
        two_step_on=user.totp_on_at is not None,
        open_sessions=sessions or 0,
        banned_at=user.banned_at,
        ban_reason=user.ban_reason,
        ban_reason_shown=user.ban_reason_shown,
        removed_at=user.removed_at,
        gone_at=user.removed_at + UNDO_FOR if user.removed_at else None,
    )


def _open(db: Session, admin: User, id: UUID) -> User:
    """Locks the person's account, if this admin may change it."""
    user = db.get(User, id)
    if not user or user.status == "closed":
        raise not_found()
    if user.is_owner:
        raise Problem(409, "last_owner", "The owner cannot be banned, removed or changed")
    if user.id == admin.id:
        raise Problem(409, "yourself", "You cannot do this to your own account")
    if user.is_admin and not admin.is_owner:
        raise Problem(403, "owner_only", "Only the owner can do this to an admin")
    db.refresh(user, with_for_update=True)
    return user


def _write(
    db: Session, admin: User, user: User, action: str, old: object, new: object, reason: str = ""
) -> None:
    id = write_down(
        db,
        f"hq.{action}",
        actor=admin.id,
        kind="admin",
        target=("user", user.id),
        details={"old": old, "new": new},
    )
    if reason:
        db.add(AdminReason(id=id, user_id=user.id, reason=reason))
    db.flush()


def ban(db: Session, admin: User, id: UUID, reason: str, show_reason: bool) -> None:
    """For good, until it is undone. The work stays exactly as it is."""
    user = _open(db, admin, id)
    if user.status == "removed":
        raise Problem(409, "removed", "This account is removed", action="Bring it back first.")
    if user.status == "banned":
        return
    user.status = "banned"
    user.banned_at, user.banned_by = func.now(), admin.id
    user.ban_reason, user.ban_reason_shown = reason, show_reason
    db.flush()
    accounts.cut_off(db, user.id)
    used = select(LoginEvent.device_hash).distinct()
    used = used.where(LoginEvent.user_id == user.id, LoginEvent.result.in_(PASSWORD_WAS_RIGHT))
    for device in db.scalars(used).all():
        accounts.block_device(db, user.id, device)
    _write(db, admin, user, "banned", "active", "banned", reason)


def undo_ban(db: Session, admin: User, id: UUID) -> None:
    user = _open(db, admin, id)
    if user.status != "banned":
        raise Problem(409, "not_banned", "This account is not banned")
    user.status = "active"
    user.banned_at = user.banned_by = user.ban_reason = None
    user.ban_reason_shown = False
    db.flush()
    db.execute(delete(BlockedDevice).where(BlockedDevice.user_id == user.id))
    _write(db, admin, user, "ban_undone", "banned", "active")


def remove(db: Session, admin: User, id: UUID, typed_name: str, reason: str) -> None:
    """Hides the account and its work at once. After 30 days the clean-up deletes both."""
    user = _open(db, admin, id)
    if (
        " ".join(typed_name.split()).casefold()
        != " ".join((user.full_name or "").split()).casefold()
    ):
        raise Problem(422, "wrong_name", "The name does not match", action="Type the full name.")
    if user.status == "removed":
        return
    old, user.status = user.status, "removed"
    user.removed_at, user.removed_by = func.now(), admin.id
    db.flush()
    accounts.cut_off(db, user.id)
    _write(db, admin, user, "removed", old, "removed", reason)


def undo_remove(db: Session, admin: User, id: UUID) -> None:
    user = _open(db, admin, id)
    if user.status != "removed":
        raise Problem(409, "not_removed", "This account is not removed")
    user.status = "banned" if user.banned_at else "active"
    user.removed_at = user.removed_by = None
    db.flush()
    _write(db, admin, user, "remove_undone", "removed", user.status)


def set_admin(db: Session, owner: User, id: UUID, admin: bool) -> None:
    user = _open(db, owner, id)
    if user.is_admin == admin:
        return
    if admin and (user.status != "active" or not user.email_verified_at or not user.totp_on_at):
        raise Problem(
            409,
            "not_ready",
            "This person cannot be an admin yet",
            action="They must confirm their email and turn on two-step sign-in first.",
        )
    user.is_admin = admin
    db.flush()
    _write(db, owner, user, "admin_added" if admin else "admin_ended", not admin, admin)


def sign_out(db: Session, admin: User, id: UUID) -> None:
    user = _open(db, admin, id)
    accounts.cut_off(db, user.id)
    _write(db, admin, user, "signed_out", None, None)


def send_reset(db: Session, admin: User, id: UUID) -> None:
    user = _open(db, admin, id)
    if user.status != "active" or not user.email:
        raise Problem(409, "not_active", "This account is banned or removed")
    accounts.ask_for_reset(db, user.email)
    _write(db, admin, user, "reset_sent", None, None)


def logbook(
    db: Session, cursor: UUID | None, limit: int
) -> tuple[list[Row[AuditEvent, str]], UUID | None]:
    query = (
        select(AuditEvent, AdminReason.reason)
        .join(AdminReason, AdminReason.id == AuditEvent.id, isouter=True)
        .where(AuditEvent.actor_kind == "admin")
        .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
    )
    if cursor and (last := db.get(AuditEvent, cursor)):
        place = tuple_(AuditEvent.created_at, AuditEvent.id)
        query = query.where(place < (last.created_at, last.id))
    rows, more = page(db, query, limit)
    return rows, rows[-1][0].id if more else None


def names(db: Session, ids: set[UUID]) -> dict[UUID, str | None]:
    found = db.execute(select(User.id, User.full_name).where(User.id.in_(ids)))
    return {row.id: row.full_name for row in found}
