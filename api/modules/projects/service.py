from collections.abc import Iterable
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session

from core.access import Database, SignedIn
from core.activity import write_down
from core.database import new_id, work_as
from core.models import User
from core.problems import not_found
from core.repeats import once
from modules.projects.models import Project, ProjectMember, ProjectSettings
from modules.projects.schemas import NewProject


def make(db: Session, user: User, body: NewProject, key: str | None = None) -> Project:
    id = new_id()
    if first := once(db, user.id, "projects.make", key, body, id):
        return _mine(db, user, first)
    work_as(db, project=id)
    project = Project(
        id=id,
        title=body.title,
        starting_point=body.starting_point,
        research_area=body.research_area or None,
        created_by=user.id,
    )
    db.add(project)
    db.flush()
    db.add(ProjectMember(project_id=id, user_id=user.id, role="owner", created_by=user.id))
    db.add(
        ProjectSettings(
            project_id=id,
            qualification_level=body.qualification_level,
            language=body.language,
            created_by=user.id,
        )
    )
    write_down(db, "project.made", actor=user.id, project=id, target=("project", id))
    db.flush()
    db.refresh(project)
    return project


def _mine(db: Session, user: User, id: UUID) -> Project:
    project = db.scalar(
        select(Project)
        .join(ProjectMember, ProjectMember.project_id == Project.id)
        .where(Project.id == id, Project.status != "deleted")
        .where(ProjectMember.user_id == user.id, ProjectMember.revoked_at.is_(None))
        .where(ProjectMember.role != "enumerator")
    )
    if not project:
        raise not_found()
    return project


def enter(db: Session, user: User, id: UUID) -> Project:
    """The one way into a project. From here on, the database shows this project only."""
    project = _mine(db, user, id)
    work_as(db, project=project.id)
    return project


def any_one(db: Session, id: UUID) -> Project | None:
    """For HQ only, after its own check, on the connection that cannot write."""
    return db.scalar(select(Project).where(Project.id == id, Project.status != "deleted"))


def owner_of(db: Session, id: UUID) -> UUID | None:
    query = select(ProjectMember.user_id).where(ProjectMember.project_id == id)
    query = query.where(ProjectMember.role == "owner", ProjectMember.revoked_at.is_(None))
    return db.scalar(query.limit(1))


def titles(db: Session, ids: Iterable[UUID]) -> dict[UUID, str]:
    """For HQ only, as above."""
    query = select(Project.id, Project.title).where(Project.id.in_(list(ids)))
    return {r.id: r.title for r in db.execute(query.where(Project.status != "deleted"))}


def every_one_of(db: Session, user: UUID) -> list[Project]:
    """For HQ only, as above. All projects that this person owns now."""
    query = select(Project).join(ProjectMember, ProjectMember.project_id == Project.id)
    query = query.where(ProjectMember.user_id == user, ProjectMember.revoked_at.is_(None))
    query = query.where(ProjectMember.role == "owner", Project.status != "deleted")
    return list(db.scalars(query.order_by(Project.created_at.desc(), Project.id.desc())))


def in_project(project_id: UUID, person: SignedIn, db: Database) -> Project:
    """Every route with a project in its address uses this check, in every module."""
    return enter(db, person.user, project_id)


InProject = Annotated[Project, Depends(in_project)]


def my_projects(
    db: Session, user: User, cursor: UUID | None, limit: int
) -> tuple[list[Project], UUID | None]:
    limit = min(max(limit, 1), 100)
    query = (
        select(Project)
        .join(ProjectMember, ProjectMember.project_id == Project.id)
        .where(ProjectMember.user_id == user.id, ProjectMember.revoked_at.is_(None))
        .where(ProjectMember.role != "enumerator", Project.status != "deleted")
        .order_by(Project.created_at.desc(), Project.id.desc())
    )
    if cursor:
        last = _mine(db, user, cursor)
        place = tuple_(Project.created_at, Project.id)
        query = query.where(place < (last.created_at, last.id))
    rows = list(db.scalars(query.limit(limit + 1)))
    return rows[:limit], rows[limit - 1].id if len(rows) > limit else None


def settings_of(db: Session, project_id: UUID, *, lock: bool = False) -> ProjectSettings:
    query = select(ProjectSettings).where(ProjectSettings.project_id == project_id)
    return db.scalars(query.with_for_update() if lock else query).one()
