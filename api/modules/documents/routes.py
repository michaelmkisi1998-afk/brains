from uuid import UUID

from fastapi import APIRouter

from core import files
from core.access import Database, SignedIn
from core.store import Link
from modules.documents.file_schemas import FileAsked, FileList, FileShown, LinkShown, NewFile
from modules.projects.service import InProject

router = APIRouter(prefix="/api/v1/projects/{project_id}/files")


def _link(link: Link) -> LinkShown:
    return LinkShown(url=link.url, expires_at=link.expires_at)


@router.post("")
def ask(body: NewFile, project: InProject, person: SignedIn, db: Database) -> FileAsked:
    """Safe to repeat: the same bytes in one project always lead to the same file."""
    digest = bytes.fromhex(body.sha256)
    file, link = files.ask(db, project.id, person.user.id, body.name, body.type, body.bytes, digest)
    return FileAsked(file=FileShown.of(file), upload=_link(link) if link else None)


@router.get("")
def every(project: InProject, db: Database) -> FileList:
    return FileList(items=[FileShown.of(f) for f in files.every(db, project.id)])


@router.get("/{file_id}")
def show(file_id: UUID, project: InProject, db: Database) -> FileShown:
    return FileShown.of(files.show(db, project.id, file_id))


@router.post("/{file_id}/complete", status_code=202)
def complete(file_id: UUID, project: InProject, person: SignedIn, db: Database) -> FileShown:
    return FileShown.of(files.complete(db, project.id, person.user.id, file_id))


@router.get("/{file_id}/download")
def download(file_id: UUID, project: InProject, db: Database) -> LinkShown:
    return _link(files.download(db, project.id, file_id))
