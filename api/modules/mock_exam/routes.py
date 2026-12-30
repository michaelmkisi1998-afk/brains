from uuid import UUID

from fastapi import APIRouter

from core.access import Database, SignedIn
from modules.mock_exam import service
from modules.mock_exam.schemas import Inspection
from modules.projects.service import InProject

router = APIRouter(prefix="/api/v1/projects/{project_id}/documents/{document_id}/inspection")


@router.get("")
def show(document_id: UUID, project: InProject, db: Database) -> Inspection:
    return service.show(db, project.id, document_id)


@router.post("", status_code=202)
def start(document_id: UUID, project: InProject, person: SignedIn, db: Database) -> Inspection:
    service.start(db, project.id, person.user.id, document_id)
    return service.show(db, project.id, document_id)
