from uuid import UUID

from fastapi import APIRouter

from core.access import Database, SignedIn
from modules.audit import service
from modules.audit.schemas import Recon
from modules.projects.service import InProject
from modules.solutions import service as solutions
from modules.solutions.schemas import ProposalShown

router = APIRouter(prefix="/api/v1/projects/{project_id}")


@router.get("/documents/{document_id}/recon")
def show(document_id: UUID, project: InProject, db: Database) -> Recon:
    return service.show(db, project.id, document_id)


@router.post("/documents/{document_id}/recon", status_code=202)
def start(document_id: UUID, project: InProject, person: SignedIn, db: Database) -> Recon:
    service.start(db, project.id, person.user.id, document_id)
    return service.show(db, project.id, document_id)


@router.post("/issues/{issue_id}/resolve", status_code=204)
def resolve(issue_id: UUID, project: InProject, person: SignedIn, db: Database) -> None:
    service.settle(db, project.id, person.user.id, issue_id, resolved=True)


@router.post("/issues/{issue_id}/reopen", status_code=204)
def reopen(issue_id: UUID, project: InProject, person: SignedIn, db: Database) -> None:
    service.settle(db, project.id, person.user.id, issue_id, resolved=False)


@router.post("/issues/{issue_id}/solution", status_code=202)
def solve(issue_id: UUID, project: InProject, person: SignedIn, db: Database) -> ProposalShown:
    made = service.solve(db, project.id, person.user.id, issue_id)
    return solutions.show(db, project.id, made)
