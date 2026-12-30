from uuid import UUID

from fastapi import APIRouter

from core.access import Database, SignedIn
from core.bodies import Key, Version
from modules.projects.service import InProject
from modules.research import service
from modules.research.schemas import (
    Affected,
    ComponentShown,
    ComponentText,
    Looked,
    NewComponent,
    NewLink,
    OperationMap,
)

router = APIRouter(prefix="/api/v1/projects/{project_id}/research")


@router.get("")
def operation_map(project: InProject, db: Database) -> OperationMap:
    return service.operation_map(db, project.id)


@router.post("", status_code=201)
def add(
    body: NewComponent,
    project: InProject,
    person: SignedIn,
    db: Database,
    key: Key = None,
) -> ComponentShown:
    return service.add(db, project.id, person.user.id, body, key)


@router.get("/{part_id}/affected")
def affected(part_id: UUID, project: InProject, db: Database) -> Affected:
    return service.affected(db, project.id, part_id)


@router.put("/{part_id}")
def change(
    part_id: UUID,
    body: ComponentText,
    version: Version,
    project: InProject,
    person: SignedIn,
    db: Database,
) -> ComponentShown:
    return service.change(db, project.id, person.user.id, part_id, body, version)


@router.post("/{part_id}/confirm")
def confirm(part_id: UUID, project: InProject, person: SignedIn, db: Database) -> ComponentShown:
    return service.confirm(db, project.id, person.user.id, part_id)


@router.delete("/{part_id}", status_code=204)
def remove(part_id: UUID, project: InProject, person: SignedIn, db: Database) -> None:
    service.remove(db, project.id, person.user.id, part_id)


@router.post("/links", status_code=201)
def join(body: NewLink, project: InProject, person: SignedIn, db: Database) -> OperationMap:
    service.join(db, project.id, person.user.id, body)
    return service.operation_map(db, project.id)


@router.delete("/links/{link_id}")
def part_ways(link_id: UUID, project: InProject, db: Database) -> OperationMap:
    service.part_ways(db, project.id, link_id)
    return service.operation_map(db, project.id)


@router.post("/looked")
def looked(body: Looked, project: InProject, db: Database) -> OperationMap:
    service.looked(db, project.id, body.target_kind, body.target_id)
    return service.operation_map(db, project.id)
