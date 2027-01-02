"""Records as they arrive from a phone. Nothing that was sent is thrown away or replaced.

Each record is saved on its own inside the request, so a bad one never holds up the others. All
of them are in the database before the phone gets its answer. If that answer is lost, the phone
sends the same again and is told that it is saved already.
"""

import json
import logging
from dataclasses import dataclass
from typing import Any, TypeGuard
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from core.database import new_id
from core.problems import Problem
from core.requests import record_error
from core.security import encrypt
from modules.fieldwork import media
from modules.fieldwork.limits import (
    MOST_RECORD_BYTES,
    MOST_RECORD_BYTES_A_DAY,
    MOST_RECORDS,
    MOST_RECORDS_A_DAY,
)
from modules.fieldwork.models import Assignment, Identifier, Media, Record, SyncEvent
from modules.fieldwork.phones import OnPhone
from modules.fieldwork.rules import SHA, Damaged, Kept, Sent, read, sort_out
from modules.fieldwork.sync_schemas import (
    AskStanding,
    Batch,
    BatchAnswer,
    RecordAnswer,
    RefusedFor,
    SentRecord,
    StandingLine,
    Standings,
)
from modules.instruments import service as instruments
from modules.instruments.service import FieldForm

log = logging.getLogger(__name__)
EVENTS = {"accepted": "accepted", "already_saved": "repeated", "conflict": "conflict"}


def text_of(record: UUID) -> bytes:
    """What the encrypted text is tied to, so that it cannot be moved to another record."""
    return f"record_text:{record}".encode()


def identity_of(record: UUID, question: UUID) -> bytes:
    return f"record_identity:{record}:{question}".encode()


@dataclass
class _Taken:
    answer: RecordAnswer
    row: UUID | None = None
    """The row that holds this copy."""
    original: UUID | None = None
    """Only if this is a new second copy."""
    number: tuple[UUID, str] | None = None
    """The form and the study number, only if the record is new."""


class _Refused(Exception):
    def __init__(self, reason: RefusedFor) -> None:
        super().__init__(reason)
        self.reason: RefusedFor = reason


def receive(db: Session, phone: OnPhone, body: Batch) -> BatchAnswer:
    if len(body.records) > MOST_RECORDS:
        raise Problem(
            *(413, "too_many_records", "Too many records at once"),
            f"The most is {MOST_RECORDS}. None of these was saved.",
            "Send them in smaller groups.",
        )
    _limit_day(db, phone)
    batch = _Batch(db, phone)
    # Always in the same order, so that two requests with the same records never block each other.
    items: list[Any] = list(body.records)
    order = sorted(range(len(items)), key=lambda n: str(_id(items[n])))
    taken = {n: batch.take(items[n]) for n in order}
    _mark_conflicts(db, phone.project, {t.original for t in taken.values() if t.original})
    _mark_numbers(db, phone.project, {t.number for t in taken.values() if t.number})
    rows = {t.row for t in taken.values() if t.row}
    standing = media.standing(db, phone.project, rows)
    marked = select(Record.id).where(Record.project_id == phone.project, Record.id.in_(rows))
    looked_at = set(db.scalars(marked.where(Record.state.in_(("review", "conflict")))))
    for one in taken.values():
        if one.row:
            one.answer.marked = one.row in looked_at
            one.answer.media = standing[one.row]
            one.answer.complete = media.all_there(standing[one.row])
    return BatchAnswer(results=[taken[n].answer for n in range(len(items))])


def ask(db: Session, phone: OnPhone, body: AskStanding) -> Standings:
    """What is still missing. The files are checked for viruses first, so this takes a while."""
    names = list({(r.id, r.sha256): r for r in body.records}.values())  # Each one once.
    rows = media.rows_of(db, phone.project, {r.id for r in names})
    named = [(r, rows.get((r.id, media.mark_of(r.sha256)))) for r in names]
    found = media.standing(db, phone.project, {row for _, row in named if row})
    return Standings(
        results=[
            StandingLine(
                id=r.id,
                sha256=r.sha256,
                saved=row is not None,
                complete=row is not None and media.all_there(found[row]),
                media=found[row] if row else [],
            )
            for r, row in named
        ]
    )


def _limit_day(db: Session, phone: OnPhone) -> None:
    query = select(func.count(), func.coalesce(func.sum(SyncEvent.sent_bytes), 0))
    query = query.where(SyncEvent.enumerator_id == phone.operator.id)
    day_ago = func.now() - func.make_interval(0, 0, 0, 1)
    number, size = db.execute(query.where(SyncEvent.created_at > day_ago)).one()
    if number >= MOST_RECORDS_A_DAY or size >= MOST_RECORD_BYTES_A_DAY:
        raise Problem(
            *(429, "too_many_today", "Too many records today"),
            "They are safe on the phone. None of these was saved.",
            "Send the rest later.",
            wait=3600,
        )


# One record


def _fields(item: Any) -> TypeGuard[dict[str, Any]]:
    return isinstance(item, dict)


def _id(item: Any) -> UUID | None:
    try:
        return UUID(item["id"])
    except (TypeError, KeyError, ValueError, AttributeError):
        return None


class _Batch:
    def __init__(self, db: Session, phone: OnPhone) -> None:
        self.db, self.phone = db, phone
        self.forms: dict[UUID, FieldForm | None] = {}

    def take(self, item: Any) -> _Taken:
        """Never raises for the sake of one record, except if the database itself is gone."""
        id = _id(item)
        text, sha = (item.get("text"), item.get("sha256")) if _fields(item) else (None, None)
        sha = sha if isinstance(sha, str) and SHA.fullmatch(sha) else None
        size = len(text.encode("utf-8", "surrogatepass")) if isinstance(text, str) else 0
        try:
            with self.db.begin_nested():
                done = self._save(item, size)
                self._note(id, sha, size, EVENTS[done.answer.status])
                return done
        except _Refused as refused:
            why = refused.reason
        except Exception as error:
            if isinstance(error, DBAPIError) and error.connection_invalidated:
                raise
            log.exception("A record could not be saved")
            record_error("api", error)
            return _Taken(_answer(id, sha, "try_again"))
        with self.db.begin_nested():
            self._note(id, sha, size, "refused", why)
        return _Taken(_answer(id, sha, "refused", why))

    def _note(
        self, id: UUID | None, sha: str | None, size: int, outcome: str, reason: str | None = None
    ) -> None:
        row = {"id": new_id(), "project_id": self.phone.project, "submission_id": id}
        row |= {"enumerator_id": self.phone.operator.id, "device_id": self.phone.device}
        row |= {"outcome": outcome, "reason": reason, "sent_bytes": size}
        row |= {"sent_mark": media.mark_of(sha) if sha else None}
        row |= {"created_by": self.phone.operator.user_id}
        self.db.execute(insert(SyncEvent).values(row).on_conflict_do_nothing())

    def _save(self, item: Any, size: int) -> _Taken:
        if size > MOST_RECORD_BYTES:
            raise _Refused("too_large")
        try:
            given = SentRecord.model_validate(item)
            sent = read(given.text, given.sha256)
        except (ValidationError, Damaged):
            raise _Refused("damaged") from None
        if sent.id != given.id:
            raise _Refused("damaged")
        if done := self._saved_before(given):
            return done
        form = self._form(sent.form)
        if not form:
            raise _Refused("unknown_form")
        return self._add(given, sent, form, sort_out(form, sent))

    def _saved_before(self, given: SentRecord) -> _Taken | None:
        rows = media.rows_of(self.db, self.phone.project, {given.id})
        if row := rows.get((given.id, media.mark_of(given.sha256))):
            how = "already_saved" if row == given.id else "conflict"
            return _Taken(_answer(given.id, given.sha256, how), row)
        return None

    def _form(self, id: UUID) -> FieldForm | None:
        """Only one that this operator has or had. That it was replaced or taken back since is no
        reason to refuse what a person said."""
        if id not in self.forms:
            had = select(Assignment.id).where(Assignment.enumerator_id == self.phone.operator.id)
            known = self.db.scalar(had.where(Assignment.instrument_version_id == id))
            project = self.phone.project
            self.forms[id] = instruments.for_field(self.db, project, id) if known else None
        return self.forms[id]

    def _add(self, given: SentRecord, sent: Sent, form: FieldForm, kept: Kept) -> _Taken:
        late = self.phone.stopped_at is not None
        row: dict[str, Any] = {"project_id": self.phone.project}
        row |= {"instrument_id": form.version.instrument_id, "instrument_version_id": sent.form}
        row |= {"enumerator_id": self.phone.operator.id, "device_id": self.phone.device}
        row |= {"record_number": kept.record_number, "answers": kept.answers}
        row |= {"consent_given": kept.consent, "validation_flags": kept.faults}
        row |= {"sent_mark": media.mark_of(given.sha256), "sent_after_revocation": late}
        row |= {"app_version": sent.app_version, "started_at": sent.started_at}
        row |= {"completed_at": sent.completed_at, "created_by": self.phone.operator.user_id}
        look = bool(kept.faults or kept.whole_text or late)
        first = {"id": sent.id, "state": "review" if look else "new"}
        number = (form.version.instrument_id, kept.record_number) if kept.record_number else None
        if self._insert(row | first, given.text, kept):
            return _Taken(_answer(sent.id, given.sha256, "accepted"), sent.id, number=number)
        # Someone has this ID. It may be this same record, sent twice at the same moment.
        if done := self._saved_before(given):
            return done
        ours = select(Record.id).where(Record.project_id == self.phone.project)
        if not self.db.scalar(ours.where(Record.id == sent.id, Record.copy_of.is_(None))):
            raise _Refused("id_taken")
        copy = new_id()
        second = {"id": copy, "copy_of": sent.id, "state": "conflict"}
        if self._insert(row | second, given.text, kept):
            answer = _answer(sent.id, given.sha256, "conflict")
            return _Taken(answer, copy, original=sent.id, number=number)
        if done := self._saved_before(given):
            return done
        raise RuntimeError("A copy is neither new nor there")

    def _insert(self, row: dict[str, Any], text: str, kept: Kept) -> bool:
        """False if the ID, or this very copy, is there already. Waits for one being saved now."""
        id = row["id"]
        row = row | {"sent_text_enc": None}
        if kept.whole_text:
            row["sent_text_enc"] = encrypt(text.encode(), text_of(id))
        added = insert(Record).values(row).on_conflict_do_nothing().returning(Record.id)
        if not self.db.scalar(added):
            return False
        same = {"project_id": row["project_id"], "submission_id": id}
        same |= {"created_by": row["created_by"]}
        names = [
            same
            | {"id": new_id(), "question_id": question}
            | {"value_enc": encrypt(json.dumps(value).encode(), identity_of(id, question))}
            for question, value in kept.identifiers.items()
        ]
        files = [
            same | {"id": new_id(), "question_id": question, "sha256": bytes.fromhex(sha)}
            for question, sha in sorted(kept.media)
        ]
        if names:
            self.db.execute(insert(Identifier), names)
        if files:
            self.db.execute(insert(Media), files)
        return True


def _answer(
    id: UUID | None, sha: str | None, status: Any, reason: RefusedFor | None = None
) -> RecordAnswer:
    return RecordAnswer(id=id, sha256=sha, status=status, reason=reason, complete=False, media=[])


# What a new record means for the others


def _mark_conflicts(db: Session, project: UUID, originals: set[UUID]) -> None:
    """Every copy waits until the researcher chooses, also if one was chosen before."""
    if not originals:
        return
    query = select(Record.id).where(Record.project_id == project)
    query = query.where(or_(Record.id.in_(originals), Record.copy_of.in_(originals)))
    # `key_share` because each new copy already holds its original by its link. A stronger lock
    # would make two phones with two copies wait for each other for ever.
    ids = db.scalars(query.order_by(Record.id).with_for_update(key_share=True)).all()
    db.execute(update(Record).where(Record.id.in_(ids)).values(state="conflict"))


def _mark_numbers(db: Session, project: UUID, numbers: set[tuple[UUID, str]]) -> None:
    """Two records with one study number are both kept, and both are marked."""
    for instrument, number in sorted(numbers):
        # One at a time for each number. Otherwise two that arrive together would not see each
        # other, and neither would be marked.
        name = f"record_number:{project}:{instrument}:{number}"
        db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(name, 0))))
        same = (Record.project_id == project, Record.instrument_id == instrument)
        rows = db.execute(
            select(Record.id, func.coalesce(Record.copy_of, Record.id).label("first"))
            .where(*same, Record.record_number == number)
            .order_by(Record.id)
        ).all()
        if len({r.first for r in rows}) > 1:
            fine = Record.state.in_(("new", "accepted"))
            these = update(Record).where(Record.id.in_([r.id for r in rows]), fine)
            db.execute(these.values(state="review"))
