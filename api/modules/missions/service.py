"""Missions: a part of the research is finished when its checks pass and the researcher says so.

It says nothing about what a university has accepted. Ranks are worked out, never stored.
"""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from core.activity import write_down
from core.database import new_id
from core.problems import Problem
from modules.documents import service as documents
from modules.exports import service as exports
from modules.missions.models import Mission
from modules.missions.schemas import Missing, MissionShown, Service

RANKS = (
    (0, "recruit"),
    (1, "scout"),
    (3, "operator"),
    (5, "specialist"),
    (8, "squad_leader"),
    (12, "field_commander"),
)
"""The last one, Vanguard, is for a whole finished thesis, which Phase 7 can tell."""
WHY: dict[Missing, tuple[str, str]] = {
    "not_exported": ("This document has no files yet", "Export it, so that its pages are checked."),
    "being_made": ("The files are not ready yet", "Wait until they are made."),
    "not_made": ("The files could not be made", "Export the document again."),
    "checks_failed": ("Some page checks did not pass", "Correct what the list names, and export."),
    "text_changed": ("The text changed after this export", "Export it again, then finish."),
}


def _newest(db: Session, project: UUID, document: UUID) -> tuple[UUID | None, Missing | None, int]:
    """The newest files, what still stands in the way, and how many checks passed."""
    made = exports.every(db, project, document)
    if not made:
        return None, "not_exported", 0
    newest = made[0]
    if newest.status == "preparing":
        return newest.id, "being_made", 0
    if newest.status != "ready":
        return newest.id, "not_made", 0
    checks = exports.shown(newest).checks
    passed = sum(c.ok for c in checks)
    if not checks or passed < len(checks):
        return newest.id, "checks_failed", passed
    current = documents.current(db, project, document)
    if not current or current.id != newest.document_version_id:
        return newest.id, "text_changed", passed
    return newest.id, None, passed


def _find(db: Session, project: UUID, document: UUID) -> Mission | None:
    query = select(Mission).where(Mission.project_id == project)
    return db.scalar(query.where(Mission.document_id == document))


def show(db: Session, project: UUID, document: UUID) -> MissionShown:
    _, missing, checks = _newest(db, project, document)
    if done := _find(db, project, document):
        return MissionShown(finished_at=done.created_at, missing=None, checks=checks)
    return MissionShown(finished_at=None, missing=missing, checks=checks)


def finish(db: Session, project: UUID, user: UUID, document: UUID) -> MissionShown:
    """Safe to ask twice: the first answer stays."""
    export, missing, _ = _newest(db, project, document)
    if not _find(db, project, document):
        if missing or not export:
            title, fix = WHY[missing or "not_exported"]
            raise Problem(409, f"mission_{missing}", title, "", fix)
        id = new_id()
        row = {"id": id, "project_id": project, "document_id": document}
        row |= {"export_id": export, "confirmed_by": user}
        added = insert(Mission).values(row).on_conflict_do_nothing().returning(Mission.id)
        if db.scalar(added):
            write_down(db, "mission.finished", actor=user, project=project, target=("mission", id))
    return show(db, project, document)


def service_of(db: Session, user: UUID) -> Service:
    """Over all of this person's projects. The database shows each person their own missions."""
    query = select(func.count()).select_from(Mission).where(Mission.confirmed_by == user)
    return rank_for(db.scalar(query) or 0)


def rank_for(finished: int) -> Service:
    held = max(i for i, (needs, _) in enumerate(RANKS) if finished >= needs)
    after = RANKS[held + 1] if held + 1 < len(RANKS) else None
    return Service(
        finished=finished,
        rank=RANKS[held][1],
        next_rank=after[1] if after else None,
        next_at=after[0] if after else None,
    )
