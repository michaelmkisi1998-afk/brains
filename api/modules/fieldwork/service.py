"""Operators, their phones and their forms, as the researcher manages them."""

from collections.abc import Iterable
from uuid import UUID

from sqlalchemy import func, insert, select
from sqlalchemy.orm import Session

from core.activity import write_down
from core.database import new_id
from core.models import Device, User
from core.problems import Problem, not_found
from core.repeats import once
from modules.fieldwork import joining
from modules.fieldwork.limits import LATE, MOST_OPERATORS
from modules.fieldwork.models import Assignment, Operator, SyncEvent
from modules.fieldwork.reading import STUDY_TIME as STUDY_TIME  # For exports, with these.
from modules.fieldwork.reading import OneRecord as OneRecord
from modules.fieldwork.reading import Wanted as Wanted
from modules.fieldwork.reading import every_record as every_record
from modules.fieldwork.reading import how_many as how_many
from modules.fieldwork.reading import operator_numbers as operator_numbers
from modules.fieldwork.schemas import (
    FormOfOperator,
    GiveForm,
    JoinCode,
    OperatorName,
    Operators,
    OperatorShown,
    Phones,
    PhoneShown,
)
from modules.instruments import service as instruments


def _find(db: Session, project: UUID, id: UUID, *, lock: bool = False) -> Operator:
    query = select(Operator).where(Operator.project_id == project, Operator.id == id)
    if lock:
        # Weak enough that records on their way in, which link to the operator, do not wait.
        query = query.with_for_update(key_share=True).execution_options(populate_existing=True)
    if found := db.scalar(query):
        return found
    raise not_found()


# Reading


def _shown(db: Session, project: UUID, rows: Iterable[Operator]) -> list[OperatorShown]:
    rows = list(rows)
    ids = [r.id for r in rows]
    query = select(Assignment).where(Assignment.project_id == project)
    given = db.scalars(query.where(Assignment.enumerator_id.in_(ids)).order_by(Assignment.id)).all()
    known = {
        v.id: v for v in instruments.versions(db, project, {a.instrument_version_id for a in given})
    }
    forms: dict[UUID, list[FormOfOperator]] = {}
    for a in given:
        version = known[a.instrument_version_id]
        forms.setdefault(a.enumerator_id, []).append(
            FormOfOperator(
                instrument_id=version.instrument_id,
                title=version.title,
                number=version.number,
                target=a.target_count,
                given_at=a.created_at,
                ended_at=a.ended_at,
                open=version.open and not a.ended_at,
            )
        )
    sent = select(SyncEvent.enumerator_id, func.max(SyncEvent.created_at))
    sent = sent.where(SyncEvent.project_id == project, SyncEvent.enumerator_id.in_(ids))
    last = {r[0]: r[1] for r in db.execute(sent.group_by(SyncEvent.enumerator_id))}
    numbers = operator_numbers(db, project)
    paused: set[UUID] = set()
    if not db.info.get("look_only"):  # That connection sees no accounts.
        stopped = select(User.id).where(User.id.in_([r.user_id for r in rows]))
        paused = set(db.scalars(stopped.where(User.status != "active")))
    return [
        OperatorShown(
            id=r.id,
            number=numbers[r.id],
            name=r.display_name,
            state="stood_down"
            if r.revoked_at
            else "paused"
            if r.user_id in paused
            else "active"
            if r.joined_at
            else "waiting",
            created_at=r.created_at,
            joined_at=r.joined_at,
            stood_down_at=r.revoked_at,
            late_until=r.revoked_at + LATE if r.revoked_at else None,
            last_sent_at=last.get(r.id),
            forms=forms.get(r.id, []),
        )
        for r in rows
    ]


def every(db: Session, project: UUID) -> Operators:
    query = select(Operator).where(Operator.project_id == project)
    rows = db.scalars(query.order_by(func.lower(Operator.display_name), Operator.id))
    return Operators(items=_shown(db, project, rows))


def show(db: Session, project: UUID, id: UUID) -> OperatorShown:
    db.flush()
    row = _find(db, project, id)
    db.refresh(row)
    return _shown(db, project, [row])[0]


def phones(db: Session, project: UUID, id: UUID) -> Phones:
    if db.info.get("look_only"):
        raise not_found()  # Phones are part of an account, which the owner sees elsewhere in HQ.
    operator = _find(db, project, id)
    query = select(Device).where(Device.user_id == operator.user_id)
    return Phones(items=[_phone(d) for d in db.scalars(query.order_by(Device.id.desc()))])


def _phone(device: Device) -> PhoneShown:
    return PhoneShown(
        id=device.id,
        platform=device.platform,  # pyright: ignore[reportArgumentType]
        app_version=device.app_version,
        joined_at=device.created_at,
        last_seen_at=device.last_seen_at,
        cut_off_at=device.revoked_at,
        late_until=device.revoked_at + LATE if device.revoked_at else None,
    )


# Changing


def add(
    db: Session, project: UUID, user: UUID, body: OperatorName, key: str | None = None
) -> OperatorShown:
    id = new_id()
    if first := once(db, user, f"operator.add:{project}", key, body, id):
        return show(db, project, first)
    count = select(func.count()).select_from(Operator).where(Operator.project_id == project)
    if (db.scalar(count) or 0) >= MOST_OPERATORS:
        raise Problem(409, "too_many_operators", "This study has too many operators")
    # Only these columns, because the app may not write the others in a new account.
    account = {"id": new_id(), "kind": "operator", "full_name": body.name}
    db.execute(insert(User).values(account))
    db.add(
        Operator(
            id=id,
            project_id=project,
            user_id=account["id"],
            display_name=body.name,
            created_by=user,
        )
    )
    write_down(db, "operator.added", actor=user, project=project, target=("operator", id))
    return show(db, project, id)


def rename(db: Session, project: UUID, user: UUID, id: UUID, body: OperatorName) -> OperatorShown:
    operator = _find(db, project, id, lock=True)
    if operator.display_name != body.name:
        operator.display_name = body.name
        account = db.get_one(User, operator.user_id)
        if account.status != "closed":  # Its name was deleted for good.
            account.full_name = body.name
        write_down(db, "operator.renamed", actor=user, project=project, target=("operator", id))
    return show(db, project, id)


def stand(db: Session, project: UUID, user: UUID, id: UUID, *, down: bool) -> OperatorShown:
    """Doing it twice changes nothing, so the 14 days cannot start again by mistake."""
    operator = _find(db, project, id, lock=True)
    if bool(operator.revoked_at) != down:
        operator.revoked_at = func.now() if down else None
        if down:
            joining.end_codes(db, operator.user_id)
        action = "operator.stood_down" if down else "operator.brought_back"
        write_down(db, action, actor=user, project=project, target=("operator", id))
    return show(db, project, id)


def _working(db: Session, project: UUID, id: UUID) -> Operator:
    operator = _find(db, project, id, lock=True)
    if operator.revoked_at:
        raise Problem(
            *(409, "stood_down", "This operator is stood down", "They get no forms and no phones."),
            "Bring them back first.",
        )
    return operator


def make_code(db: Session, project: UUID, user: UUID, id: UUID) -> JoinCode:
    operator = _working(db, project, id)
    if db.get_one(User, operator.user_id).status == "closed":
        raise Problem(
            *(409, "operator_closed", "This operator was removed by BRAINS"),
            action="Add them again as a new operator.",
        )
    code = joining.make_code(db, operator)
    write_down(db, "operator.code_made", actor=user, project=project, target=("operator", id))
    return code


def cut_off(db: Session, project: UUID, user: UUID, id: UUID, phone: UUID) -> PhoneShown:
    """For good. The same phone can join again with a new code."""
    operator = _find(db, project, id, lock=True)
    device = db.scalar(select(Device).where(Device.id == phone, Device.user_id == operator.user_id))
    if not device:
        raise not_found()
    if not device.revoked_at:
        device.revoked_at = func.now()
        db.flush()
        db.refresh(device)
        write_down(
            db, "operator.phone_cut_off", actor=user, project=project, target=("device", phone)
        )
    return _phone(device)


# Forms


def give(db: Session, project: UUID, user: UUID, id: UUID, body: GiveForm) -> OperatorShown:
    """An operator has one open version of each form, so that nobody has to choose in the field."""
    operator = _working(db, project, id)
    found = [
        v
        for v in instruments.versions(db, project)
        if (v.instrument_id, v.number) == (body.instrument_id, body.number)
    ]
    if not found:
        raise Problem(404, "form_not_found", "This published form was not found")
    if not found[0].open:
        raise Problem(409, "form_archived", "This form is put away", action="Bring it back first.")
    query = select(Assignment).where(Assignment.enumerator_id == operator.id)
    query = query.where(Assignment.instrument_id == body.instrument_id)
    rows = {a.instrument_version_id: a for a in db.scalars(query)}
    for version, row in rows.items():
        if version != found[0].id and not row.ended_at:
            row.ended_at = func.now()
    db.flush()  # The old one ends first, because only one may be open.
    row = rows.get(found[0].id)
    if not row:
        row = Assignment(project_id=project, enumerator_id=operator.id, created_by=user)
        row.instrument_id, row.instrument_version_id = body.instrument_id, found[0].id
        db.add(row)
    row.target_count, row.ended_at = body.target, None
    db.flush()
    write_down(db, "operator.form_given", actor=user, project=project, target=("operator", id))
    return show(db, project, id)


def take_back(db: Session, project: UUID, user: UUID, id: UUID, instrument: UUID) -> OperatorShown:
    operator = _find(db, project, id, lock=True)
    query = select(Assignment).where(Assignment.enumerator_id == operator.id)
    rows = db.scalars(query.where(Assignment.instrument_id == instrument)).all()
    if not rows:
        raise not_found()
    for row in rows:
        if not row.ended_at:
            row.ended_at = func.now()
            what = ("operator", id)
            write_down(db, "operator.form_taken_back", actor=user, project=project, target=what)
    return show(db, project, id)
