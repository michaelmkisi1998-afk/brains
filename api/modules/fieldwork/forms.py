"""The forms on a phone: every version that the operator has or had."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.problems import not_found
from modules.fieldwork.models import Assignment
from modules.fieldwork.phones import OnPhone
from modules.fieldwork.sync_schemas import PhoneForm, PhoneFormShown
from modules.instruments import service as instruments


def every(db: Session, phone: OnPhone) -> list[PhoneForm]:
    query = select(Assignment).where(Assignment.enumerator_id == phone.operator.id)
    rows = {a.instrument_version_id: a for a in db.scalars(query.order_by(Assignment.id))}
    known = {v.id: v for v in instruments.versions(db, phone.project, rows)}
    return [
        PhoneForm(
            id=id,
            instrument_id=known[id].instrument_id,
            title=known[id].title,
            kind=known[id].kind,
            number=known[id].number,
            checksum=known[id].checksum,
            target=row.target_count,
            open=known[id].open and not row.ended_at and not phone.stopped_at,
        )
        for id, row in rows.items()
    ]


def one(db: Session, phone: OnPhone, id: UUID) -> PhoneFormShown:
    """Also one that was taken back, because a record on the phone may still need its words."""
    for form in every(db, phone):
        if form.id == id:
            definition = instruments.for_field(db, phone.project, id).definition
            return PhoneFormShown(**form.model_dump(), definition=definition)
    raise not_found()
