"""How an approved solution reaches the text. The versions before and after are both saved."""

from collections.abc import Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.documents import service
from modules.documents.models import Section
from modules.documents.section_schemas import SectionText
from modules.solutions import service as solutions
from modules.solutions.service import Now, Wanted


def content(row: Section) -> dict[str, Any]:
    return {"heading": row.heading, "level": row.level, "blocks": row.draft_content}


def _rows(db: Session, project: UUID, ids: Sequence[UUID], lock: bool) -> list[Section]:
    query = select(Section).where(Section.project_id == project, Section.id.in_(ids))
    query = query.where(Section.removed_at.is_(None))
    if lock:
        service.hold(db, project, ids)
        query = query.execution_options(populate_existing=True)
    return list(db.scalars(query))


def read(db: Session, project: UUID, ids: Sequence[UUID], lock: bool) -> dict[UUID, Now]:
    return {
        row.id: Now(row.heading, row.row_version, content(row), row.document_id)
        for row in _rows(db, project, ids, lock)
    }


def write(
    db: Session, project: UUID, user: UUID, proposal: UUID, changes: Sequence[Wanted]
) -> None:
    rows = {row.id: row for row in _rows(db, project, [c.target for c in changes], True)}
    by_document: dict[UUID, list[Wanted]] = {}
    for change in changes:
        by_document.setdefault(rows[change.target].document_id, []).append(change)
    for document, some in by_document.items():
        service.snapshot(db, project, user, document, "Before a solution was applied")
        for change in some:
            new = SectionText.model_validate(change.content)
            service.rewrite(db, rows[change.target], new)
        db.flush()
        authors = {c.target: "ai_accepted" if c.by_ai else "researcher" for c in some}
        service.save_solution(db, project, user, document, proposal, authors)


def clean(db: Session, project: UUID, after: dict[str, Any]) -> dict[str, Any]:
    body = service.checked(db, project, after)
    return body.model_dump(mode="json")


solutions.register("section", read, write, clean)
