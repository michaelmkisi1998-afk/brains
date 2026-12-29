from uuid import UUID

from fastapi import APIRouter

from core.access import Database, SignedIn
from core.sandbox import FileType
from modules.exports import response, service
from modules.exports.response import Which
from modules.exports.schemas import (
    ExportLink,
    ExportList,
    ExportShown,
    ResponseList,
    ResponseShown,
)
from modules.projects.service import InProject

router = APIRouter(prefix="/api/v1/projects/{project_id}")


@router.post("/documents/{document_id}/exports", status_code=202)
def make(document_id: UUID, project: InProject, person: SignedIn, db: Database) -> ExportShown:
    return service.shown(service.make(db, project.id, person.user.id, document_id))


@router.get("/documents/{document_id}/exports")
def every(document_id: UUID, project: InProject, db: Database) -> ExportList:
    rows = service.every(db, project.id, document_id)
    return ExportList(items=[service.shown(p) for p in rows])


@router.get("/exports/{export_id}")
def show(export_id: UUID, project: InProject, db: Database) -> ExportShown:
    return service.shown(service.show(db, project.id, export_id))


@router.get("/exports/{export_id}/{type}")
def download(export_id: UUID, type: FileType, project: InProject, db: Database) -> ExportLink:
    link = service.download(db, project.id, export_id, type)
    return ExportLink(url=link.url, expires_at=link.expires_at)


@router.post("/documents/{document_id}/responses", status_code=202)
def make_response(
    document_id: UUID, project: InProject, person: SignedIn, db: Database
) -> ResponseShown:
    return response.shown(response.make(db, project.id, person.user.id, document_id))


@router.get("/documents/{document_id}/responses")
def every_response(document_id: UUID, project: InProject, db: Database) -> ResponseList:
    rows = response.every(db, project.id, document_id)
    return ResponseList(items=[response.shown(p) for p in rows])


@router.get("/responses/{response_id}")
def show_response(response_id: UUID, project: InProject, db: Database) -> ResponseShown:
    return response.shown(response.show(db, project.id, response_id))


@router.get("/responses/{response_id}/{which}/{type}")
def download_response(
    response_id: UUID, which: Which, type: FileType, project: InProject, db: Database
) -> ExportLink:
    link = response.download(db, project.id, response_id, which, type)
    return ExportLink(url=link.url, expires_at=link.expires_at)
