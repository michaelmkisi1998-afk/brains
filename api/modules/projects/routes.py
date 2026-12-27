from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header

from core.access import Database, SignedIn
from modules.projects import service
from modules.projects.schemas import NewProject, ProjectList, ProjectShown
from modules.projects.service import InProject

router = APIRouter(prefix="/api/v1/projects")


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
