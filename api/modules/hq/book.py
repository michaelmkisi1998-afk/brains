"""The Logbook: what each admin did. And two small tools for the lists in HQ."""

from uuid import UUID

from sqlalchemy import Row, Select, select, tuple_
from sqlalchemy.orm import Session

from core.activity import write_down
from core.models import AdminReason, AuditEvent, User


def like(typed: str) -> str:
    """Finds the letters themselves. "%" and "_" have no special meaning."""
    for sign in "\\%_":
        typed = typed.replace(sign, "\\" + sign)
    return f"%{typed}%"


def page[*Ts](db: Session, query: Select[*Ts], limit: int) -> tuple[list[Row[*Ts]], bool]:
    limit = min(max(limit, 1), 100)
    rows = list(db.execute(query.limit(limit + 1)))
    return rows[:limit], len(rows) > limit


def write(
    db: Session,
    admin: User,
    action: str,
    old: object,
    new: object,
    target: tuple[str, UUID] | None = None,
    person: UUID | None = None,
) -> UUID:
    values = {"old": old, "new": new}
    if person:
        values["person"] = str(person)
    return write_down(
        db, f"hq.{action}", actor=admin.id, kind="admin", target=target, details=values
    )


def every(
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
