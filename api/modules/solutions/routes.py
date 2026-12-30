from uuid import UUID

from fastapi import APIRouter

from core.access import Database, SignedIn
from modules.projects.service import InProject
from modules.solutions import service
from modules.solutions.schemas import Edited, ProposalList, ProposalShown, Rejected, Undo

router = APIRouter(prefix="/api/v1/projects/{project_id}/solutions")


@router.get("")
def every(
    project: InProject,
    db: Database,
    issue_id: UUID | None = None,
    feedback_item_id: UUID | None = None,
) -> ProposalList:
    return ProposalList(
        items=service.every(db, project.id, issue=issue_id, feedback=feedback_item_id)
    )


@router.get("/{solution_id}")
def show(solution_id: UUID, project: InProject, db: Database) -> ProposalShown:
    return service.show(db, project.id, solution_id)


@router.put("/{solution_id}/changes/{change_id}")
def edit(
    solution_id: UUID, change_id: UUID, body: Edited, project: InProject, db: Database
) -> ProposalShown:
    service.edit(db, project.id, solution_id, change_id, body.after)
    return service.show(db, project.id, solution_id)


@router.post("/{solution_id}/approve")
def approve(solution_id: UUID, project: InProject, person: SignedIn, db: Database) -> ProposalShown:
    service.approve(db, project.id, person.user.id, solution_id)
    return service.show(db, project.id, solution_id)


@router.post("/{solution_id}/reject")
def reject(
    solution_id: UUID, body: Rejected, project: InProject, person: SignedIn, db: Database
) -> ProposalShown:
    service.reject(db, project.id, person.user.id, solution_id, body.reason)
    return service.show(db, project.id, solution_id)


@router.post("/{solution_id}/undo")
def undo(
    solution_id: UUID, body: Undo, project: InProject, person: SignedIn, db: Database
) -> ProposalShown:
    back = service.undo(db, project.id, person.user.id, solution_id, anyway=body.anyway)
    return service.show(db, project.id, back.id)
