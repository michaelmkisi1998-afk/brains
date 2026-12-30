from uuid import UUID

from fastapi import APIRouter

from core.access import Database, SignedIn
from core.bodies import Key, Version
from modules.projects.service import InProject
from modules.references import claims, service
from modules.references.claim_schemas import Claims
from modules.references.library import (
    CitesShown,
    Held,
    Library,
    NewReference,
    ReferenceShown,
    ReferenceText,
    Search,
    SectionCites,
    Written,
    WrittenAdded,
)
from modules.references.schemas import Found

router = APIRouter(prefix="/api/v1/projects/{project_id}/references")
claim_router = APIRouter(prefix="/api/v1/projects/{project_id}/documents/{document_id}")


@claim_router.get("/claims")
def every_claim(document_id: UUID, project: InProject, db: Database) -> Claims:
    return claims.every(db, project.id, document_id)


@claim_router.post("/sections/{section_id}/citations")
def look_of(
    document_id: UUID, section_id: UUID, body: SectionCites, project: InProject, db: Database
) -> CitesShown:
    return service.look_of(db, project.id, document_id, section_id, body.cites)


@claim_router.post("/claims/check", status_code=202)
def check_claims(document_id: UUID, project: InProject, person: SignedIn, db: Database) -> Claims:
    return claims.start(db, project.id, person.user.id, document_id)


@router.get("")
def every(project: InProject, db: Database) -> Library:
    return service.every(db, project.id)


@router.post("/search")
def search(body: Search, project: InProject, person: SignedIn, db: Database) -> Found:
    """Asks every supplier at once, and names those that did not answer. Nothing is saved."""
    with service.a_turn(person.user.id):
        service.may_search(person.user.id)
        db.commit()  # The suppliers may take half a minute, and others need the connection.
        return service.search(body.about)


@router.post("", status_code=201)
def add(
    body: NewReference, project: InProject, person: SignedIn, db: Database, key: Key = None
) -> ReferenceShown:
    return service.add(db, project.id, person.user.id, body, key)


@router.post("/written", status_code=201)
def add_written(
    body: Written, project: InProject, person: SignedIn, db: Database, key: Key = None
) -> WrittenAdded:
    return service.add_written(db, project.id, person.user.id, body, key)


@router.get("/{reference_id}")
def show(reference_id: UUID, project: InProject, db: Database) -> ReferenceShown:
    return service.show(db, project.id, reference_id)


@router.put("/{reference_id}")
def change(
    reference_id: UUID,
    body: ReferenceText,
    version: Version,
    project: InProject,
    person: SignedIn,
    db: Database,
) -> ReferenceShown:
    return service.change(db, project.id, person.user.id, reference_id, body, version)


@router.delete("/{reference_id}", status_code=204)
def remove(reference_id: UUID, project: InProject, person: SignedIn, db: Database) -> None:
    service.remove(db, project.id, person.user.id, reference_id)


@router.post("/{reference_id}/check", status_code=202)
def check(reference_id: UUID, project: InProject, person: SignedIn, db: Database) -> ReferenceShown:
    return service.check(db, project.id, person.user.id, reference_id)


@router.post("/{reference_id}/take-real")
def take_real(
    reference_id: UUID, project: InProject, person: SignedIn, db: Database
) -> ReferenceShown:
    return service.take_real(db, project.id, person.user.id, reference_id)


@router.post("/{reference_id}/held")
def have_it(
    reference_id: UUID, body: Held, project: InProject, person: SignedIn, db: Database
) -> ReferenceShown:
    return service.have_it(db, project.id, person.user.id, reference_id, body.file_id)
