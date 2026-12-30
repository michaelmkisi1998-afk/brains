from uuid import UUID

from fastapi import APIRouter

from core.access import Database, SignedIn
from modules.projects.service import InProject
from modules.reports import drafting
from modules.reports.schemas import AskedFor, DraftPartShown
from modules.solutions import service as solutions
from modules.solutions.schemas import ProposalShown

router = APIRouter(prefix="/api/v1/projects/{project_id}")


@router.get("/drafts")
def parts(project: InProject, db: Database) -> list[DraftPartShown]:
    """What can be drafted now, and what the study has to say first."""
    return drafting.every_part(db, project.id)


@router.post("/documents/{document_id}/sections/{section_id}/draft", status_code=202)
def draft(
    document_id: UUID,
    section_id: UUID,
    body: AskedFor,
    project: InProject,
    person: SignedIn,
    db: Database,
) -> ProposalShown:
    made = drafting.start(db, project.id, person.user.id, document_id, section_id, body)
    return solutions.show(db, project.id, made)
