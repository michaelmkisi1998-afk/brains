"""For the phone. Every route but the first needs the phone's token, which opens nothing else."""

from uuid import UUID

from fastapi import APIRouter

from core import switches
from core.access import Database, FromVisitor
from core.requests import BIGGEST_BODY
from modules.fieldwork import forms, joining, media, receiving
from modules.fieldwork.limits import (
    MOST_ANSWERS_IN_GROUPS,
    MOST_FILES_IN_RECORD,
    MOST_MEDIA_BYTES,
    MOST_RECORD_BYTES,
    MOST_RECORDS,
)
from modules.fieldwork.phones import AnyPhone, OpeningPhone, SendingPhone
from modules.fieldwork.sync_schemas import (
    AskStanding,
    AskUpload,
    Batch,
    BatchAnswer,
    Join,
    Joined,
    MediaAnswer,
    MediaName,
    PhoneFormShown,
    SendingLimits,
    Standings,
    WhoAmI,
)
from modules.instruments.service import MOST_ROWS

router = APIRouter(prefix="/api/v1/sync")
LIMITS = SendingLimits(
    records=MOST_RECORDS,
    record_bytes=MOST_RECORD_BYTES,
    batch_bytes=BIGGEST_BODY,
    media_bytes=MOST_MEDIA_BYTES,
    group_rows=MOST_ROWS,
    group_answers=MOST_ANSWERS_IN_GROUPS,
    record_files=MOST_FILES_IN_RECORD,
)


@router.post("/join")
def join(body: Join, db: Database, visitor: FromVisitor) -> Joined:
    """Safe to repeat with the same code and secret, as after a lost answer."""
    return joining.join(db, body, visitor)


@router.get("/me")
def me(phone: AnyPhone, db: Database) -> WhoAmI:
    return WhoAmI(
        operator_id=phone.operator.id,
        operator_name=phone.operator.display_name,
        study=phone.study,
        state="stopped" if phone.stopped_at else "active",
        send_until=phone.send_until,
        maintenance=switches.now(db).maintenance,
        forms=forms.every(db, phone),
        limits=LIMITS,
    )


@router.get("/forms/{form_id}")
def form(form_id: UUID, phone: OpeningPhone, db: Database) -> PhoneFormShown:
    """A whole form. It never changes, so the phone needs it once."""
    return forms.one(db, phone, form_id)


@router.post("/records")
def send(body: Batch, phone: SendingPhone, db: Database) -> BatchAnswer:
    """Each record gets its own answer. Safe to repeat."""
    return receiving.receive(db, phone, body)


@router.post("/records/standing")
def standing(body: AskStanding, phone: SendingPhone, db: Database) -> Standings:
    """Whether records and all their files have arrived, and so may be cleared from the phone."""
    return receiving.ask(db, phone, body)


@router.post("/media")
def ask_upload(body: AskUpload, phone: SendingPhone, db: Database) -> MediaAnswer:
    """A link for one file of a saved record. Safe to repeat, which gives a new link."""
    return media.ask(db, phone, body)


@router.post("/media/confirm")
def confirm(body: MediaName, phone: SendingPhone, db: Database) -> MediaAnswer:
    """The file was sent. Its check takes a moment, so ask for the standing later."""
    return media.confirm(db, phone, body)
