from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header
from fastapi.responses import RedirectResponse

from core import files
from core.access import Database, SignedIn
from modules.documents import service
from modules.documents.models import Section, SectionVersion
from modules.documents.section_schemas import (
    DocumentChanges,
    DocumentList,
    DocumentOpened,
    DocumentShown,
    Move,
    NewDocument,
    NewSection,
    NewVersion,
    SavedSection,
    SectionLine,
    SectionShown,
    SectionText,
    Split,
    VersionList,
    VersionOpened,
    VersionShown,
)
from modules.projects.service import InProject

router = APIRouter(prefix="/api/v1/projects/{project_id}")
ONE = "/documents/{document_id}"
SECTION = ONE + "/sections/{section_id}"
Version = Annotated[int, Header(alias="If-Match")]
"""The row_version of the section that was changed. An older one is refused with 412."""
Key = Annotated[str | None, Header(alias="Idempotency-Key")]


def _lines(rows: list[Section]) -> list[SectionLine]:
    return [SectionLine.model_validate(row) for row in rows]


def _shown(row: Section) -> SectionShown:
    line = SectionLine.model_validate(row).model_dump()
    blocks = service.blocks_of(row.draft_content)
    return SectionShown(**line, blocks=blocks, updated_at=row.updated_at)


@router.get("/pictures/{picture_id}", status_code=307, response_class=RedirectResponse)
def picture(picture_id: UUID, project: InProject, db: Database) -> RedirectResponse:
    link = files.picture_link(db, project.id, picture_id)
    return RedirectResponse(link.url, headers={"Cache-Control": "private, max-age=240"})


@router.get("/documents")
def every(project: InProject, db: Database) -> DocumentList:
    rows = service.every(db, project.id)
    return DocumentList(items=[DocumentShown.model_validate(d) for d in rows])


@router.post("/documents", status_code=201)
def make(
    body: NewDocument, project: InProject, person: SignedIn, db: Database, key: Key = None
) -> DocumentShown:
    return DocumentShown.model_validate(service.make(db, project.id, person.user.id, body, key))


@router.get(ONE)
def show(document_id: UUID, project: InProject, db: Database) -> DocumentOpened:
    document = service.show(db, project.id, document_id)
    rows = service.sections(db, project.id, document_id)
    return DocumentOpened(document=DocumentShown.model_validate(document), sections=_lines(rows))


@router.patch(ONE)
def change(
    document_id: UUID,
    body: DocumentChanges,
    project: InProject,
    person: SignedIn,
    db: Database,
) -> DocumentShown:
    done = service.change(db, project.id, person.user.id, document_id, body)
    return DocumentShown.model_validate(done)


@router.post(ONE + "/confirm")
def confirm(document_id: UUID, project: InProject, person: SignedIn, db: Database) -> DocumentShown:
    done = service.confirm(db, project.id, person.user.id, document_id)
    return DocumentShown.model_validate(done)


@router.post(ONE + "/sections", status_code=201)
def add_section(
    document_id: UUID,
    body: NewSection,
    project: InProject,
    person: SignedIn,
    db: Database,
    key: Key = None,
) -> SectionShown:
    return _shown(service.add(db, project.id, person.user.id, document_id, body, key))


@router.get(SECTION)
def read_section(
    document_id: UUID, section_id: UUID, project: InProject, db: Database
) -> SectionShown:
    return _shown(service.section(db, project.id, document_id, section_id))


@router.put(SECTION)
def write_section(
    document_id: UUID,
    section_id: UUID,
    body: SectionText,
    version: Version,
    project: InProject,
    db: Database,
) -> SectionShown:
    return _shown(service.write(db, project.id, document_id, section_id, body, version))


@router.delete(SECTION)
def remove_section(
    document_id: UUID,
    section_id: UUID,
    version: Version,
    project: InProject,
    person: SignedIn,
    db: Database,
) -> list[SectionLine]:
    user = person.user.id
    return _lines(service.remove(db, project.id, user, document_id, section_id, version))


@router.post(SECTION + "/looks-right")
def looks_right(
    document_id: UUID, section_id: UUID, version: Version, project: InProject, db: Database
) -> SectionLine:
    row = service.looks_right(db, project.id, document_id, section_id, version)
    return SectionLine.model_validate(row)


@router.post(SECTION + "/move")
def move_section(
    document_id: UUID,
    section_id: UUID,
    body: Move,
    version: Version,
    project: InProject,
    db: Database,
) -> list[SectionLine]:
    return _lines(service.move(db, project.id, document_id, section_id, body, version))


@router.post(SECTION + "/split")
def split_section(
    document_id: UUID,
    section_id: UUID,
    body: Split,
    version: Version,
    project: InProject,
    person: SignedIn,
    db: Database,
) -> list[SectionLine]:
    user = person.user.id
    return _lines(service.split(db, project.id, user, document_id, section_id, body, version))


@router.post(SECTION + "/join")
def join_section(
    document_id: UUID, section_id: UUID, version: Version, project: InProject, db: Database
) -> list[SectionLine]:
    return _lines(service.join(db, project.id, document_id, section_id, version))


@router.get(ONE + "/versions")
def versions(document_id: UUID, project: InProject, db: Database) -> VersionList:
    rows = service.versions(db, project.id, document_id)
    return VersionList(items=[VersionShown.model_validate(v) for v in rows])


@router.post(ONE + "/versions", status_code=201)
def save_version(
    document_id: UUID, body: NewVersion, project: InProject, person: SignedIn, db: Database
) -> VersionShown:
    made = service.save(db, project.id, person.user.id, document_id, body.label)
    return VersionShown.model_validate(made)


def _saved(row: SectionVersion) -> SavedSection:
    return SavedSection.model_validate(
        {
            "section_id": row.section_id,
            "heading": row.heading,
            "level": row.level,
            "part": row.part,
            "blocks": row.content,
        }
    )


@router.get(ONE + "/versions/{version_id}")
def version(document_id: UUID, version_id: UUID, project: InProject, db: Database) -> VersionOpened:
    found, inside = service.version(db, project.id, document_id, version_id)
    return VersionOpened(
        version=VersionShown.model_validate(found), sections=[_saved(row) for row in inside]
    )


@router.post(ONE + "/versions/{version_id}/bring-back", status_code=201)
def bring_back(
    document_id: UUID, version_id: UUID, project: InProject, person: SignedIn, db: Database
) -> VersionShown:
    made = service.bring_back(db, project.id, person.user.id, document_id, version_id)
    return VersionShown.model_validate(made)
