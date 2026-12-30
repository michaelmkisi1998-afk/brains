"""Out of date marks. BRAINS warns, and never changes the marked work by itself."""

from collections.abc import Iterable
from typing import Literal
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from core.database import new_id
from core.models import StaleMark

Target = tuple[Literal["section", "component"], UUID]


def mark(
    db: Session, project: UUID, user: UUID, targets: Iterable[Target], cause: tuple[str, UUID]
) -> None:
    for kind, id in targets:
        row = {"id": new_id(), "project_id": project, "target_kind": kind, "target_id": id}
        row |= {"cause_kind": cause[0], "cause_id": cause[1], "created_by": user}
        db.execute(insert(StaleMark).values(row).on_conflict_do_nothing())


def clear(db: Session, project: UUID, targets: Iterable[Target]) -> int:
    """These were looked at, or changed to match."""
    done = 0
    for kind, id in targets:
        query = update(StaleMark).where(StaleMark.project_id == project)
        query = query.where(StaleMark.target_kind == kind, StaleMark.target_id == id)
        cleared = query.where(StaleMark.cleared_at.is_(None)).values(cleared_at=func.now())
        done += len(db.scalars(cleared.returning(StaleMark.id)).all())
    return done


def every(db: Session, project: UUID) -> list[StaleMark]:
    query = select(StaleMark).where(StaleMark.project_id == project)
    return list(db.scalars(query.where(StaleMark.cleared_at.is_(None)).order_by(StaleMark.id)))
