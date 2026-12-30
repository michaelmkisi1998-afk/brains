from uuid import UUID

from fastapi import APIRouter

from core.access import Database, SignedIn
from core.bodies import Key, Version
from modules.instruments import service
from modules.instruments.schemas import (
    DraftText,
    FormCheck,
    Instruments,
    InstrumentShown,
    NewInstrument,
    PublishedShown,
)
from modules.projects.service import InProject

router = APIRouter(prefix="/api/v1/projects/{project_id}/instruments")


@router.get("")
def every(project: InProject, db: Database) -> Instruments:
    return service.every(db, project.id)


@router.post("", status_code=201)
def make(
    body: NewInstrument, project: InProject, person: SignedIn, db: Database, key: Key = None
) -> InstrumentShown:
    return service.make(db, project.id, person.user.id, body, key)


@router.get("/{instrument_id}")
def show(instrument_id: UUID, project: InProject, db: Database) -> InstrumentShown:
    return service.show(db, project.id, instrument_id)


@router.put("/{instrument_id}/draft")
def save(
    instrument_id: UUID,
    body: DraftText,
    version: Version,
    project: InProject,
    person: SignedIn,
    db: Database,
) -> InstrumentShown:
    """Saves the whole draft. `If-Match` is the draft's `row_version`."""
    return service.save(db, project.id, person.user.id, instrument_id, body, version)


@router.post("/{instrument_id}/draft", status_code=201)
def start_again(
    instrument_id: UUID, project: InProject, person: SignedIn, db: Database, key: Key = None
) -> InstrumentShown:
    """A new draft, copied from the newest published version."""
    return service.start_again(db, project.id, person.user.id, instrument_id, key)


@router.get("/{instrument_id}/draft/check")
def look_over(instrument_id: UUID, project: InProject, db: Database) -> FormCheck:
    return service.look_over(db, project.id, instrument_id)


@router.get("/{instrument_id}/versions/{number}")
def published(instrument_id: UUID, number: int, project: InProject, db: Database) -> PublishedShown:
    return service.published(db, project.id, instrument_id, number)


@router.post("/{instrument_id}/versions/{number}/publish")
def publish(
    instrument_id: UUID,
    number: int,
    version: Version,
    project: InProject,
    person: SignedIn,
    db: Database,
) -> InstrumentShown:
    """Final. `If-Match` is the draft's `row_version`. Sent twice, it publishes once."""
    return service.publish(db, project.id, person.user.id, instrument_id, number, version)


@router.post("/{instrument_id}/archive")
def archive(
    instrument_id: UUID, project: InProject, person: SignedIn, db: Database
) -> InstrumentShown:
    return service.put_away(db, project.id, person.user.id, instrument_id, away=True)


@router.post("/{instrument_id}/bring-back")
def bring_back(
    instrument_id: UUID, project: InProject, person: SignedIn, db: Database
) -> InstrumentShown:
    return service.put_away(db, project.id, person.user.id, instrument_id, away=False)
