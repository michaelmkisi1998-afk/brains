"""Records as the researcher sees them, and what the researcher decides about them.

A record itself never changes. A decision is a new line beside it, and the newest one counts.
"""

import json
from collections.abc import Iterable
from datetime import UTC, datetime, time, timedelta
from typing import Any, Literal, cast
from uuid import UUID

from sqlalchemy import Select, func, or_, select, tuple_, update
from sqlalchemy.orm import Session, aliased

from core import files
from core.activity import write_down
from core.database import new_id
from core.problems import Problem, not_found
from core.security import decrypt
from modules.fieldwork import media
from modules.fieldwork.models import Identifier, Record, Review
from modules.fieldwork.reading import STUDY_TIME, STUDY_ZONE
from modules.fieldwork.receiving import identity_of, text_of
from modules.fieldwork.schemas import (
    ChosenCopy,
    CountLine,
    Counts,
    DayLine,
    Days,
    Fault,
    IdentifyingAnswer,
    Identity,
    MediaLink,
    MediaOpened,
    MediaShown,
    NewReview,
    RecordLine,
    Records,
    RecordShown,
    RecordState,
    ReviewShown,
)
from modules.instruments import service as instruments

_first = func.coalesce(Record.copy_of, Record.id)
_waiting = Record.state.in_(("review", "conflict"))
"""For the researcher. All copies of a record wait together."""


def _lines() -> Select[*tuple[Any, ...]]:
    """Without the answers, which may be long and are never needed in a list."""
    other = aliased(Record)
    same_number = (
        select(other.id)
        .where(other.project_id == Record.project_id, other.instrument_id == Record.instrument_id)
        .where(other.record_number == Record.record_number)
        .where(func.coalesce(other.copy_of, other.id) != _first)
        .exists()
    )
    return select(
        *(Record.id, Record.copy_of, Record.instrument_id, Record.instrument_version_id),
        *(Record.enumerator_id, Record.record_number, Record.consent_given, Record.state),
        *(Record.sent_after_revocation, Record.started_at, Record.completed_at),
        Record.created_at,
        func.jsonb_array_length(Record.validation_flags).label("faults"),
        same_number.label("same_number"),
    )


def _shown(db: Session, project: UUID, rows: Iterable[Any]) -> list[RecordLine]:
    rows = list(rows)
    versions = instruments.versions(db, project, {r.instrument_version_id for r in rows})
    numbers = {v.id: v.number for v in versions}
    return [
        RecordLine(
            id=r.id,
            copy_of=r.copy_of,
            instrument_id=r.instrument_id,
            number=numbers[r.instrument_version_id],
            operator_id=r.enumerator_id,
            record_number=r.record_number,
            same_number=r.same_number,
            consent=r.consent_given,
            state=r.state,
            late=r.sent_after_revocation,
            faults=r.faults,
            started_at=r.started_at,
            completed_at=r.completed_at,
            received_at=r.created_at,
        )
        for r in rows
    ]


def page(
    db: Session,
    project: UUID,
    form: UUID | None,
    operator: UUID | None,
    state: RecordState | Literal["waiting"] | None,
    cursor: UUID | None,
    limit: int,
) -> Records:
    limit = min(max(limit, 1), 100)
    query = _lines().where(Record.project_id == project)
    if form:
        query = query.where(Record.instrument_id == form)
    if operator:
        query = query.where(Record.enumerator_id == operator)
    if state == "waiting":
        query = query.where(_waiting, Record.copy_of.is_(None))
    elif state:
        query = query.where(Record.state == state)
    if cursor:
        last = _find(db, project, cursor)
        query = query.where(tuple_(Record.created_at, Record.id) < (last.created_at, last.id))
    query = query.order_by(Record.created_at.desc(), Record.id.desc())
    rows = db.execute(query.limit(limit + 1)).all()
    items = _shown(db, project, rows[:limit])
    return Records(items=items, next=items[-1].id if len(rows) > limit else None)


def counts(db: Session, project: UUID) -> Counts:
    def only(*where: Any) -> Any:
        return func.count().filter(*where)

    first = Record.copy_of.is_(None)
    other = aliased(Record)
    counts_still = select(other.id).where(other.project_id == project, other.copy_of == Record.id)
    counts_still = counts_still.where(other.state != "set_aside").exists()
    query = select(
        Record.instrument_id,
        Record.enumerator_id.label("operator_id"),
        only(first).label("received"),
        only(first, Record.consent_given.is_(False)).label("refused_consent"),
        only(first, _waiting).label("waiting"),
        only(first, Record.state == "set_aside", ~counts_still).label("set_aside"),
        func.max(Record.created_at).label("last_received_at"),
    )
    query = query.where(Record.project_id == project)
    query = query.group_by(Record.instrument_id, Record.enumerator_id)
    rows = db.execute(query.order_by(Record.instrument_id, Record.enumerator_id)).mappings()
    return Counts(items=[CountLine.model_validate(dict(r)) for r in rows])


def by_day(
    db: Session,
    project: UUID,
    form: UUID | None,
    operator: UUID | None,
    days: int,
    now: datetime | None = None,
) -> Days:
    """When they reached BRAINS, not when they were made: the clock of a phone may be wrong."""
    today = (now or datetime.now(UTC)).astimezone(STUDY_TIME).date()
    first = today - timedelta(days=days - 1)
    day = func.date(func.timezone(STUDY_ZONE, Record.created_at))
    query = select(day, func.count()).where(Record.project_id == project, Record.copy_of.is_(None))
    begins = datetime.combine(first, time(), STUDY_TIME)
    ends = datetime.combine(today + timedelta(days=1), time(), STUDY_TIME)
    query = query.where(Record.created_at >= begins, Record.created_at < ends)
    if form:
        query = query.where(Record.instrument_id == form)
    if operator:
        query = query.where(Record.enumerator_id == operator)
    found = {r[0]: r[1] for r in db.execute(query.group_by(day))}
    every = (first + timedelta(days=n) for n in range(days))
    items = [DayLine(day=one, received=found.get(one, 0)) for one in every]
    return Days(time_zone=STUDY_ZONE, items=items)


def _find(db: Session, project: UUID, id: UUID) -> Record:
    query = select(Record).where(Record.project_id == project, Record.id == id)
    if found := db.scalar(query.execution_options(populate_existing=True)):
        return found
    raise not_found()


def _family(db: Session, project: UUID, record: Record, *, lock: bool = False) -> list[Record]:
    """All copies of one record, the first one first."""
    first = record.copy_of or record.id
    query = select(Record).where(Record.project_id == project)
    query = query.where(or_(Record.id == first, Record.copy_of == first))
    if lock:
        query = query.order_by(Record.id).with_for_update(key_share=True)
    rows = db.scalars(query.execution_options(populate_existing=True)).all()
    return sorted(rows, key=lambda r: (r.copy_of is not None, r.created_at, r.id))


def _closed(db: Session, record: Record) -> set[str]:
    """If one version of the form calls a question identifying, the owner's look shows its answers
    in none of them. The researcher may have marked it only after the first records came."""
    if not db.info.get("look_only"):
        return set()
    return instruments.identifying_keys(db, record.project_id, record.instrument_id)


def _without(answers: dict[str, Any], closed: set[str]) -> dict[str, Any]:
    def left(value: Any) -> Any:
        if isinstance(value, dict):
            return _without(cast("dict[str, Any]", value), closed)
        return [left(one) for one in cast("list[Any]", value)] if isinstance(value, list) else value

    return {key: left(value) for key, value in answers.items() if key not in closed}


def show(db: Session, project: UUID, id: UUID) -> RecordShown:
    db.flush()
    record = _find(db, project, id)
    closed = _closed(db, record)
    [line] = _shown(db, project, db.execute(_lines().where(Record.id == id)).all())
    family = _family(db, project, record)
    same: list[UUID] = []
    if line.same_number:
        query = select(Record.id).where(Record.project_id == project)
        query = query.where(Record.instrument_id == record.instrument_id)
        query = query.where(Record.record_number == record.record_number)
        same = list(
            db.scalars(query.where(Record.id.not_in([r.id for r in family])).order_by(Record.id))
        )
    reviews = select(Review).where(Review.project_id == project, Review.submission_id == id)
    return RecordShown(
        **line.model_dump(),
        app_version=record.app_version,
        answers=_without(record.answers, closed) if closed else record.answers,
        closed=sorted(closed),
        fault_list=[Fault.model_validate(f) for f in record.validation_flags],
        media=_media(db, project, record, closed),
        reviews=[
            ReviewShown(decision=r.decision, reason=r.reason, created_at=r.created_at)  # pyright: ignore[reportArgumentType]
            for r in db.scalars(reviews.order_by(Review.id.desc()))
        ],
        copies=[r.id for r in family] if len(family) > 1 else [],
        same_number_ids=same,
    )


def _row_of(answers: dict[str, Any], key: str, sha: str) -> int | None:
    groups: list[list[Any]] = [value for value in answers.values() if isinstance(value, list)]
    for rows in groups:
        for n, row in enumerate(rows):
            if isinstance(row, dict) and cast("dict[str, Any]", row).get(key) == sha:
                return n
    return None


def _media(db: Session, project: UUID, record: Record, closed: set[str]) -> list[MediaShown]:
    found = media.with_files(db, project, [record.id])
    asked = instruments.questions(db, project, {m.question_id for m, _ in found})
    out: list[MediaShown] = []
    for one, file in found:
        question = asked[one.question_id]
        if question.key in closed:
            continue  # Closed to the owner's look, so nothing true could be said about it.
        state, reason = media.state_of(file)
        out.append(
            MediaShown(
                id=one.id,
                question_key=question.key,
                identifying=question.identifying,
                state=state,  # pyright: ignore[reportArgumentType]
                reason=reason,
                row=None
                if question.identifying
                else _row_of(record.answers, question.key, one.sha256.hex()),
            )
        )
    return out


def media_link(db: Session, project: UUID, id: UUID, media_id: UUID) -> MediaOpened:
    closed = _closed(db, _find(db, project, id))
    for one, file in media.with_files(db, project, [id]):
        if one.id != media_id:
            continue
        question = instruments.questions(db, project, [one.question_id])[one.question_id]
        if question.key in closed:
            raise not_found()
        if question.identifying:
            raise Problem(
                *(409, "identifying", "This file shows who a person is"),
                action="Open the names of this record. That is written down.",
            )
        if not file:
            raise Problem(409, "file_not_ready", "This file has not arrived yet")
        link = files.download_field(db, project, file.id, question.key)
        return MediaOpened(url=link.url, expires_at=link.expires_at)
    raise not_found()


def identity(db: Session, project: UUID, user: UUID, id: UUID) -> Identity:
    """Who the person is. Each look is written down."""
    record = _find(db, project, id)
    query = select(Identifier).where(Identifier.project_id == project)
    rows = db.scalars(query.where(Identifier.submission_id == id).order_by(Identifier.id)).all()
    found = media.with_files(db, project, [id])
    ids = {r.question_id for r in rows} | {m.question_id for m, _ in found}
    asked = instruments.questions(db, project, ids)
    links: list[MediaLink] = []
    for one, file in found:
        question = asked[one.question_id]
        if question.identifying and file and file.status == "clean":
            link = files.download_field(db, project, file.id, question.key)
            links.append(
                MediaLink(
                    media_id=one.id,
                    question_key=question.key,
                    url=link.url,
                    expires_at=link.expires_at,
                )
            )
    whole = record.sent_text_enc
    out = Identity(
        answers=[
            IdentifyingAnswer(
                question_key=asked[r.question_id].key,
                value=json.loads(decrypt(r.value_enc, identity_of(id, r.question_id))),
            )
            for r in rows
        ],
        media=links,
        sent_text=decrypt(whole, text_of(id)).decode() if whole else None,
    )
    write_down(db, "record.identity_opened", actor=user, project=project, target=("record", id))
    return out


# Deciding


def _decide(
    db: Session, project: UUID, user: UUID, record: Record, decision: str, reason: str
) -> None:
    """The same decision again, as after a lost answer, adds nothing."""
    query = select(Review).where(Review.project_id == project, Review.submission_id == record.id)
    last = db.scalar(query.order_by(Review.id.desc()).limit(1))
    if record.state == decision and last and (last.decision, last.reason) == (decision, reason):
        return
    row = Review(id=new_id(), project_id=project, submission_id=record.id, created_by=user)
    row.decision, row.reason = decision, reason
    db.add(row)
    db.execute(update(Record).where(Record.id == record.id).values(state=decision))
    details = {"decision": decision}
    target = ("record", record.id)
    write_down(db, "record.reviewed", actor=user, project=project, target=target, details=details)


def review(db: Session, project: UUID, user: UUID, id: UUID, body: NewReview) -> RecordShown:
    family = _family(db, project, _find(db, project, id), lock=True)
    record = next(r for r in family if r.id == id)
    chosen = [r for r in family if r.state not in ("conflict", "set_aside")]
    if len(family) > 1 and (record.state == "conflict" or (chosen and record not in chosen)):
        raise Problem(
            *(409, "choose_a_copy", "This record has more than one copy"),
            "Only one of them can count.",
            "Compare them, then choose the one to keep.",
        )
    _decide(db, project, user, record, body.decision, body.reason)
    return show(db, project, id)


def choose(db: Session, project: UUID, user: UUID, id: UUID, body: ChosenCopy) -> RecordShown:
    """Keeps every copy. The chosen one counts, and the others are set aside. It can be chosen
    again, if it was the wrong one."""
    family = _family(db, project, _find(db, project, id), lock=True)
    if len(family) < 2:
        raise Problem(409, "no_conflict", "This record has only one copy")
    if body.keep not in {r.id for r in family}:
        raise Problem(404, "copy_not_found", "This is not a copy of this record")
    if set(body.seen) != {r.id for r in family}:
        raise Problem(
            *(409, "another_copy", "Another copy arrived while you were looking"),
            action="Look at it before you choose.",
        )
    for record in family:
        decision = "accepted" if record.id == body.keep else "set_aside"
        _decide(db, project, user, record, decision, body.reason)
    return show(db, project, body.keep)
