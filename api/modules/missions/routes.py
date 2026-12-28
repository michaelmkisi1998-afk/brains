from uuid import UUID

from fastapi import APIRouter

from core.access import Database, SignedIn
from modules.missions import service
from modules.missions.schemas import MissionShown, Service
from modules.projects.service import InProject

router = APIRouter(prefix="/api/v1/projects/{project_id}")
mine = APIRouter(prefix="/api/v1")


@router.get("/documents/{document_id}/mission")
def show(document_id: UUID, project: InProject, db: Database) -> MissionShown:
    return service.show(db, project.id, document_id)


@router.post("/documents/{document_id}/mission")
def finish(document_id: UUID, project: InProject, person: SignedIn, db: Database) -> MissionShown:
    return service.finish(db, project.id, person.user.id, document_id)


@mine.get("/me/service")
def my_service(person: SignedIn, db: Database) -> Service:
    return service.service_of(db, person.user.id)
