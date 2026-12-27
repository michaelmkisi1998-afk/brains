from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header

from core.access import Database, SignedIn
from modules.projects import service
from modules.projects.models import Project
from modules.projects.schemas import NewProject, ProjectList, ProjectShown

router = APIRouter(prefix="/api/v1/projects")


def in_project(project_id: UUID, person: SignedIn, db: Database) -> Project:
    """Every route with a project in its address uses this check."""
    return service.enter(db, person.user, project_id)


InProject = Annotated[Project, Depends(in_project)]


@router.post("", status_code=201)
def make(
    body: NewProject,
    person: SignedIn,
    db: Database,
    idempotency_key: Annotated[str | None, Header()] = None,
) -> ProjectShown:
    return ProjectShown.model_validate(service.make(db, person.user, body, idempotency_key))


@router.get("")
def mine(
    person: SignedIn, db: Database, cursor: UUID | None = None, limit: int = 50
) -> ProjectList:
    rows, more = service.my_projects(db, person.user, cursor, limit)
    return ProjectList(items=[ProjectShown.model_validate(p) for p in rows], next=more)


@router.get("/{project_id}")
def one(project: InProject) -> ProjectShown:
    return ProjectShown.model_validate(project)
