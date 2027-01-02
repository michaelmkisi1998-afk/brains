"""For the researcher. What the phone uses is in sync_routes.py."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query

from core.access import Database, SignedIn
from core.bodies import Key
from modules.fieldwork import records, service
from modules.fieldwork.schemas import (
    ChosenCopy,
    Counts,
    Days,
    GiveForm,
    Identity,
    JoinCode,
    MediaOpened,
    NewReview,
    OperatorName,
    Operators,
    OperatorShown,
    Phones,
    PhoneShown,
    Records,
    RecordShown,
    RecordState,
)
from modules.projects.service import InProject

router = APIRouter(prefix="/api/v1/projects/{project_id}")


@router.get("/operators")
def operators(project: InProject, db: Database) -> Operators:
    return service.every(db, project.id)


@router.post("/operators", status_code=201)
def add_operator(
    body: OperatorName, project: InProject, person: SignedIn, db: Database, key: Key = None
) -> OperatorShown:
    """The operator cannot join before a code is made."""
    return service.add(db, project.id, person.user.id, body, key)


@router.get("/operators/{operator_id}")
def operator(operator_id: UUID, project: InProject, db: Database) -> OperatorShown:
    return service.show(db, project.id, operator_id)


@router.put("/operators/{operator_id}")
def rename_operator(
    operator_id: UUID, body: OperatorName, project: InProject, person: SignedIn, db: Database
) -> OperatorShown:
    return service.rename(db, project.id, person.user.id, operator_id, body)


@router.post("/operators/{operator_id}/code", status_code=201)
def make_code(operator_id: UUID, project: InProject, person: SignedIn, db: Database) -> JoinCode:
    """For one phone, within 7 days. Shown this once, and it ends the code before it."""
    return service.make_code(db, project.id, person.user.id, operator_id)


@router.post("/operators/{operator_id}/stand-down")
def stand_down(
    operator_id: UUID, project: InProject, person: SignedIn, db: Database
) -> OperatorShown:
    """No more forms, on any phone. Finished records still arrive for 14 days, and are marked."""
    return service.stand(db, project.id, person.user.id, operator_id, down=True)


@router.post("/operators/{operator_id}/bring-back")
def bring_back(
    operator_id: UUID, project: InProject, person: SignedIn, db: Database
) -> OperatorShown:
    """With the forms and phones as they were, except a phone that was cut off by itself."""
    return service.stand(db, project.id, person.user.id, operator_id, down=False)


@router.get("/operators/{operator_id}/phones")
def phones(operator_id: UUID, project: InProject, db: Database) -> Phones:
    return service.phones(db, project.id, operator_id)


@router.post("/operators/{operator_id}/phones/{phone_id}/cut-off")
def cut_off(
    operator_id: UUID, phone_id: UUID, project: InProject, person: SignedIn, db: Database
) -> PhoneShown:
    return service.cut_off(db, project.id, person.user.id, operator_id, phone_id)


@router.post("/operators/{operator_id}/forms")
def give_form(
    operator_id: UUID, body: GiveForm, project: InProject, person: SignedIn, db: Database
) -> OperatorShown:
    """Given again, it changes the target or brings the form back."""
    return service.give(db, project.id, person.user.id, operator_id, body)


@router.post("/operators/{operator_id}/forms/{instrument_id}/take-back")
def take_back_form(
    operator_id: UUID, instrument_id: UUID, project: InProject, person: SignedIn, db: Database
) -> OperatorShown:
    return service.take_back(db, project.id, person.user.id, operator_id, instrument_id)


@router.get("/records")
def every_record(
    project: InProject,
    db: Database,
    form: UUID | None = None,
    operator: UUID | None = None,
    state: RecordState | Literal["waiting"] | None = None,
    cursor: UUID | None = None,
    limit: int = 50,
) -> Records:
    """`waiting`: every record that waits for the researcher, as the counts have it."""
    return records.page(db, project.id, form, operator, state, cursor, limit)


@router.get("/records/counts")
def counts(project: InProject, db: Database) -> Counts:
    """For each form and operator that has sent something."""
    return records.counts(db, project.id)


@router.get("/records/days")
def days(
    project: InProject,
    db: Database,
    form: UUID | None = None,
    operator: UUID | None = None,
    days: Annotated[int, Query(ge=1, le=90)] = 30,
) -> Days:
    """How many records arrived on each of the last days, by the clock of the study."""
    return records.by_day(db, project.id, form, operator, days)


@router.get("/records/{record_id}")
def record(record_id: UUID, project: InProject, db: Database) -> RecordShown:
    return records.show(db, project.id, record_id)


@router.get("/records/{record_id}/media/{media_id}/download")
def media_link(record_id: UUID, media_id: UUID, project: InProject, db: Database) -> MediaOpened:
    return records.media_link(db, project.id, record_id, media_id)


@router.post("/records/{record_id}/identity")
def identity(record_id: UUID, project: InProject, person: SignedIn, db: Database) -> Identity:
    """Who the person is. A POST, because each look is written down."""
    return records.identity(db, project.id, person.user.id, record_id)


@router.post("/records/{record_id}/review")
def review(
    record_id: UUID, body: NewReview, project: InProject, person: SignedIn, db: Database
) -> RecordShown:
    return records.review(db, project.id, person.user.id, record_id, body)


@router.post("/records/{record_id}/choose")
def choose(
    record_id: UUID, body: ChosenCopy, project: InProject, person: SignedIn, db: Database
) -> RecordShown:
    """Ends a conflict. Gives back the copy that was kept."""
    return records.choose(db, project.id, person.user.id, record_id, body)
