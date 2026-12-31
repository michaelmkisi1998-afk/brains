"""Everyone with an account: finding them, banning, removing, and undoing both.

The database checks the same limits again (migration 0011).
"""

from collections.abc import Collection
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, func, or_, select, text, tuple_
from sqlalchemy.orm import Session

from core import accounts
from core.models import AdminReason, BlockedDevice, Device, LoginEvent, SignIn, User
from core.problems import Problem, not_found
from modules.hq import book, markers
from modules.hq.schemas import PersonLine, PersonShown, StudyOf
from modules.projects import service as projects

UNDO_FOR = timedelta(days=30)
PASSWORD_WAS_RIGHT = ("signed_in", "right_password", "right_code", "banned", "password_reset")
"""A wrong password may come from a stranger, whose device must not be blocked."""

_seen = select(func.max(SignIn.last_seen_at)).where(SignIn.user_id == User.id).scalar_subquery()


def studies(db: Session, view: Session, users: Collection[UUID]) -> dict[UUID, StudyOf]:
    """`view` is the owner's look, which alone may ask which study an operator belongs to."""
    if not users:
        return {}
    asked = text("SELECT user_id, project_id FROM brains_studies_of(:u)")
    of = {r.user_id: r.project_id for r in view.execute(asked, {"u": list(users)})}
    titles = projects.titles(view, set(of.values()))
    owners = {id: projects.owner_of(view, id) for id in titles}
    names = book.names(db, {id for id in owners.values() if id})
    return {
        user: StudyOf(
            project_id=project,
            title=titles[project],
            researcher_id=owner,
            researcher_name=names.get(owner) if owner else None,
        )
        for user, project in of.items()
        if project in titles
        for owner in (owners[project],)
    }


def find(
    db: Session,
    typed: str,
    status: str | None,
    kind: str | None,
    cursor: UUID | None,
    limit: int,
    view: Session | None = None,
) -> tuple[list[PersonLine], UUID | None]:
    """With `view`, also the study of each operator."""
    query = select(User, _seen).order_by(User.created_at.desc(), User.id.desc())
    if typed.strip():
        words = book.like(typed.strip())
        query = query.where(or_(User.full_name.ilike(words), User.email.ilike(words)))
    query = query.where(User.status == status if status else User.status != "closed")
    if kind:
        query = query.where(User.kind == kind)
    if cursor and (last := db.get(User, cursor)):
        query = query.where(tuple_(User.created_at, User.id) < (last.created_at, last.id))
    rows, more = book.page(db, query, limit)
    operators = [user.id for user, _ in rows if user.kind == "operator"]
    known = studies(db, view, operators) if view else {}
    items = [
        PersonLine.model_validate(user).model_copy(
            update={"last_seen_at": seen, "study": known.get(user.id)}
        )
        for user, seen in rows
    ]
    return items, items[-1].id if more else None


def show(db: Session, id: UUID, view: Session | None = None) -> PersonShown:
    user = db.get(User, id)
    if not user:
        raise not_found()
    now = select(func.count(), func.max(SignIn.last_seen_at)).where(SignIn.user_id == id)
    sessions = db.scalar(
        select(func.count()).where(
            SignIn.user_id == id,
            SignIn.revoked_at.is_(None),
            SignIn.expires_at > func.now(),
            SignIn.device_id.is_(None),
        )
    )
    phones = select(func.count()).where(Device.user_id == id, Device.revoked_at.is_(None))
    known = studies(db, view, [id]) if view and user.kind == "operator" else {}
    _, seen = db.execute(now).one()
    return PersonShown(
        **PersonLine.model_validate(user).model_dump(exclude={"last_seen_at", "study"}),
        study=known.get(id),
        last_seen_at=seen,
        email_verified_at=user.email_verified_at,
        two_step_on=user.totp_on_at is not None,
        open_sessions=sessions or 0,
        phones=db.scalar(phones) or 0,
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
    id = book.write(db, admin, action, old, new, ("user", user.id))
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
    block_devices(db, user.id)
    markers.keep(db, "banned", user.id)
    _write(db, admin, user, "banned", "active", "banned", reason)


def block_devices(db: Session, user: UUID) -> None:
    used = select(LoginEvent.device_hash).distinct()
    used = used.where(LoginEvent.user_id == user, LoginEvent.result.in_(PASSWORD_WAS_RIGHT))
    for device in db.scalars(used).all():
        accounts.block_device(db, user, device)


def undo_ban(db: Session, admin: User, id: UUID) -> None:
    user = _open(db, admin, id)
    if user.status != "banned":
        raise Problem(409, "not_banned", "This account is not banned")
    user.status = "active"
    user.banned_at = user.banned_by = user.ban_reason = None
    user.ban_reason_shown = False
    db.flush()
    db.execute(delete(BlockedDevice).where(BlockedDevice.user_id == user.id))
    markers.keep(db, "ban_undone", user.id)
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
    markers.keep(db, "removed", user.id)
    _write(db, admin, user, "removed", old, "removed", reason)


def undo_remove(db: Session, admin: User, id: UUID) -> None:
    user = _open(db, admin, id)
    if user.status != "removed":
        raise Problem(409, "not_removed", "This account is not removed")
    if user.removed_at and user.removed_at < datetime.now(UTC) - UNDO_FOR:
        raise Problem(409, "too_late", "The 30 days are over, and this account is being deleted")
    user.status = "banned" if user.banned_at else "active"
    user.removed_at = user.removed_by = None
    db.flush()
    markers.keep(db, "remove_undone", user.id)
    _write(db, admin, user, "remove_undone", "removed", user.status)


def set_admin(db: Session, owner: User, id: UUID, admin: bool) -> None:
    user = _open(db, owner, id)
    _signs_in(user)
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
    if not admin:  # Making someone an admin is never repeated by itself.
        markers.keep(db, "admin_ended", user.id)
    _write(db, owner, user, "admin_added" if admin else "admin_ended", not admin, admin)


def _signs_in(user: User) -> None:
    """Ending the token of a phone would strand the records on it, so nothing here does that."""
    if user.kind == "operator":
        raise Problem(
            *(409, "operator", "An operator does not sign in"),
            "They have no password and no browser, only phones. BRAINS never signs a phone out, "
            "because there may be records on it that are still to come.",
            "Ban them to stop their phones at once. The researcher can also stand them down.",
        )


def sign_out(db: Session, admin: User, id: UUID) -> None:
    user = _open(db, admin, id)
    _signs_in(user)
    accounts.cut_off(db, user.id)
    _write(db, admin, user, "signed_out", None, None)


def send_reset(db: Session, admin: User, id: UUID) -> None:
    user = _open(db, admin, id)
    _signs_in(user)
    if user.status != "active" or not user.email:
        raise Problem(409, "not_active", "This account is banned or removed")
    accounts.ask_for_reset(db, user.email)
    _write(db, admin, user, "reset_sent", None, None)
