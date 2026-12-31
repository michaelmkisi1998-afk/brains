"""Records read one after another for an export, however many there are."""

import json
from collections.abc import Collection, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import Select, Text, cast, func, select, tuple_
from sqlalchemy.orm import Session

from core.security import decrypt
from modules.fieldwork.models import Identifier, Operator, Record
from modules.fieldwork.receiving import identity_of
from modules.fieldwork.schemas import RecordState

PAGE = 50
"""Records in memory at one time, as text. Each is at most 400 KB (limits.py), and Python may need
four times as much for it."""
STUDY_TIME = timezone(timedelta(hours=3))
"""Tanzania, which never changes its clocks. A study has no time zone of its own yet."""
STUDY_ZONE = "Africa/Dar_es_Salaam"


@dataclass(frozen=True)
class Wanted:
    form: UUID
    states: tuple[RecordState, ...]
    refusals: bool
    """Also those who did not consent."""


@dataclass(frozen=True, slots=True)
class OneRecord:
    id: UUID
    copy_of: UUID | None
    version: UUID
    operator: UUID
    record_number: str | None
    consent: bool | None
    state: str
    late: bool
    started_at: datetime | None
    completed_at: datetime | None
    received_at: datetime
    faults: list[dict[str, Any]]
    answers: dict[str, Any]
    incomplete: bool
    """More was sent than the answers hold, such as a record that is too big. All of it is in the
    text that is kept apart, which nobody reads here."""
    names: dict[UUID, Any] = field(default_factory=dict[UUID, Any])
    """The identifying answers that were asked for, by question. In a repeat group: a list of
    [row, answer]."""


def _these[*Ts](query: Select[*Ts], project: UUID, wanted: Wanted) -> Select[*Ts]:
    query = query.where(Record.project_id == project, Record.instrument_id == wanted.form)
    return query.where(Record.state.in_(wanted.states))


_agreed = Record.consent_given.is_distinct_from(False)


_incomplete = Record.sent_text_enc.is_not(None)


@dataclass(frozen=True)
class HowMany:
    records: int
    """That will be read."""
    refusals_left_out: int
    incomplete: int
    """Among those that will be read."""


def how_many(db: Session, project: UUID, wanted: Wanted) -> HowMany:
    query = select(
        *(func.count().filter(_agreed), func.count().filter(~_agreed)),
        func.count().filter(_incomplete),  # A refusal never is: the database sees to that.
    )
    agreed, refused, incomplete = db.execute(_these(query, project, wanted)).one()
    if wanted.refusals:
        return HowMany(agreed + refused, 0, incomplete)
    return HowMany(agreed, refused, incomplete)


def every_record(
    db: Session, project: UUID, wanted: Wanted, names: Collection[UUID] = ()
) -> Iterator[OneRecord]:
    """The first to arrive first. `names` are the questions whose identifying answers are read too,
    and whoever asks for them writes that down. Use a steady transaction, or a record that changes
    in between could be missed or read twice."""
    query = select(
        *(Record.id, Record.copy_of, Record.instrument_version_id, Record.enumerator_id),
        *(Record.record_number, Record.consent_given, Record.state, Record.sent_after_revocation),
        *(Record.started_at, Record.completed_at, Record.created_at, Record.validation_flags),
        _incomplete.label("incomplete"),
        # As text, because the same as Python objects can take ten times the memory.
        cast(Record.answers, Text).label("answers"),
    )
    query = _these(query, project, wanted).order_by(Record.created_at, Record.id).limit(PAGE)
    if not wanted.refusals:
        query = query.where(_agreed)
    place = tuple_(Record.created_at, Record.id)
    rows = db.execute(query).all()
    while rows:
        apart = _names(db, project, [r.id for r in rows], names) if names else {}
        for r in rows:
            yield OneRecord(
                id=r.id,
                copy_of=r.copy_of,
                version=r.instrument_version_id,
                operator=r.enumerator_id,
                record_number=r.record_number,
                consent=r.consent_given,
                state=r.state,
                late=r.sent_after_revocation,
                started_at=r.started_at,
                completed_at=r.completed_at,
                received_at=r.created_at,
                faults=r.validation_flags,
                answers=json.loads(r.answers),
                incomplete=r.incomplete,
                names={
                    question: json.loads(decrypt(value, identity_of(r.id, question)))
                    for question, value in apart.get(r.id, ())
                },
            )
        if len(rows) < PAGE:
            return
        rows = db.execute(query.where(place > (rows[-1].created_at, rows[-1].id))).all()


def _names(
    db: Session, project: UUID, records: Sequence[UUID], questions: Collection[UUID]
) -> dict[UUID, list[tuple[UUID, bytes]]]:
    """Still closed. They are opened for one record at a time, because a small text can become
    very large as Python objects."""
    query = select(Identifier.submission_id, Identifier.question_id, Identifier.value_enc)
    query = query.where(Identifier.project_id == project, Identifier.submission_id.in_(records))
    out: dict[UUID, list[tuple[UUID, bytes]]] = {}
    for record, question, value in db.execute(query.where(Identifier.question_id.in_(questions))):
        out.setdefault(record, []).append((question, value))
    return out


def operator_numbers(db: Session, project: UUID) -> dict[UUID, int]:
    """1 for the first who was added. It stays the same, because no operator is ever deleted, and
    it says nothing about who they are."""
    query = select(Operator.id).where(Operator.project_id == project)
    ids = db.scalars(query.order_by(Operator.created_at, Operator.id))
    return {id: n for n, id in enumerate(ids, 1)}
