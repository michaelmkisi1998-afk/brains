from uuid import UUID

from fastapi import APIRouter

from core.access import Database, SignedIn
from core.bodies import Key, Version
from modules.feedback import rules, service
from modules.feedback.schemas import (
    CommentShown,
    CommentText,
    CommentWithChanges,
    NewComments,
    Orders,
    Pasted,
    Separated,
)
from modules.projects.service import InProject
from modules.solutions import service as solutions
from modules.solutions.schemas import ProposalShown

router = APIRouter(prefix="/api/v1/projects/{project_id}")


@router.get("/orders")
def every(project: InProject, db: Database) -> Orders:
    return service.orders(db, project.id)


@router.get("/orders/{comment_id}")
def show(comment_id: UUID, project: InProject, db: Database) -> CommentWithChanges:
    """One comment, with what was changed for it."""
    comment = service.one(db, project.id, comment_id)
    return service.with_changes(db, project.id, [comment])[0]


@router.post("/orders/separate")
def separate(body: Pasted, project: InProject) -> Separated:
    """Takes pasted comments apart, for the researcher to check. Nothing is saved."""
    return Separated(comments=rules.separate(body.text))


@router.post("/orders", status_code=201)
def add(
    body: NewComments, project: InProject, person: SignedIn, db: Database, key: Key = None
) -> Orders:
    return service.add(db, project.id, person.user.id, body, key)


@router.put("/orders/{comment_id}")
def change(
    comment_id: UUID,
    body: CommentText,
    version: Version,
    project: InProject,
    person: SignedIn,
    db: Database,
) -> CommentShown:
    return service.change(db, project.id, person.user.id, comment_id, body, version)


@router.post("/orders/{comment_id}/resolve")
def resolve(comment_id: UUID, project: InProject, person: SignedIn, db: Database) -> CommentShown:
    return service.settle(db, project.id, person.user.id, comment_id, resolved=True)


@router.post("/orders/{comment_id}/reopen")
def reopen(comment_id: UUID, project: InProject, person: SignedIn, db: Database) -> CommentShown:
    return service.settle(db, project.id, person.user.id, comment_id, resolved=False)


@router.post("/documents/{document_id}/orders/{comment_id}/solution", status_code=202)
def solve(
    document_id: UUID, comment_id: UUID, project: InProject, person: SignedIn, db: Database
) -> ProposalShown:
    made = service.solve(db, project.id, person.user.id, comment_id, document_id)
    return solutions.show(db, project.id, made)
