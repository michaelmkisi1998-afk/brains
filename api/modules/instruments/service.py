"""Forms: a draft that can change, and published versions that never do.

Every answer from the field belongs to one published version. A change is a new version, so an old
answer can always be read beside the exact words that were asked.
"""

import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from hashlib import sha256
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.activity import write_down
from core.bodies import Body
from core.database import new_id
from core.problems import Problem, changed_elsewhere, not_found
from core.repeats import once
from modules.instruments import content
from modules.instruments.checks import CANNOT_BE_SAVED, SERVED, check, coverage
from modules.instruments.checks import MOST_ROWS as MOST_ROWS
from modules.instruments.checks import STUDY_NUMBER as STUDY_NUMBER
from modules.instruments.definition import FormDefinition
from modules.instruments.form_rules import BLANK as BLANK  # For field work, with look().
from modules.instruments.form_rules import MEDIA as MEDIA
from modules.instruments.form_rules import look as look
from modules.instruments.models import ChoiceOption, FormQuestion, FormVersion, Instrument
from modules.instruments.schemas import (
    DraftText,
    Finding,
    FormCheck,
    FormDraft,
    InstrumentLine,
    Instruments,
    InstrumentShown,
    NewInstrument,
    PublishedLine,
    PublishedShown,
    Serves,
)
from modules.instruments.starters import starter
from modules.research import service as research

MOST_FORMS = 100


# Reading


def _find(db: Session, project: UUID, id: UUID, *, lock: bool = False) -> Instrument:
    """With `lock`, one change to a form at a time: its draft, its versions and its name."""
    query = select(Instrument).where(Instrument.project_id == project, Instrument.id == id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    if found := db.scalar(query):
        return found
    raise not_found()


def _versions(db: Session, project: UUID, id: UUID) -> list[FormVersion]:
    query = select(FormVersion).where(FormVersion.project_id == project)
    query = query.where(FormVersion.instrument_id == id).order_by(FormVersion.number.desc())
    return list(db.scalars(query.execution_options(populate_existing=True)))


def _draft_of(rows: Sequence[FormVersion]) -> FormVersion | None:
    return next((r for r in rows if r.status == "draft"), None)


def _published_line(row: FormVersion) -> PublishedLine:
    if not row.published_at or not row.definition_sha256:
        raise RuntimeError("The database refuses this")
    return PublishedLine(
        number=row.number,
        published_at=row.published_at,
        retired_at=row.retired_at,
        checksum=row.definition_sha256.hex(),
    )


def every(db: Session, project: UUID) -> Instruments:
    numbers: dict[tuple[UUID, str], int] = {}
    query = select(FormVersion.instrument_id, FormVersion.status, func.max(FormVersion.number))
    query = query.where(FormVersion.project_id == project)
    for id, status, number in db.execute(
        query.group_by(FormVersion.instrument_id, FormVersion.status)
    ):
        numbers[id, status] = number
    rows = select(Instrument).where(Instrument.project_id == project)
    return Instruments(
        items=[
            InstrumentLine(
                id=r.id,
                kind=r.kind,  # pyright: ignore[reportArgumentType]
                title=r.title,
                archived_at=r.archived_at,
                draft_number=numbers.get((r.id, "draft")),
                published_number=numbers.get((r.id, "published")),
            )
            for r in db.scalars(rows.order_by(Instrument.id.desc()))
        ]
    )


def _here(db: Session, project: UUID, serves: Serves) -> Serves:
    """Without the parts that were removed from the study since."""
    if not serves:
        return serves
    known = {p.id for p in research.every(db, project)}
    kept = {key: [i for i in ids if i in known] for key, ids in serves.items()}
    return {key: ids for key, ids in kept.items() if ids}


def _form_draft(db: Session, project: UUID, row: FormVersion) -> FormDraft:
    definition, serves = content.read(db, row)
    return FormDraft(
        number=row.number,
        row_version=row.row_version,
        updated_at=row.updated_at,
        definition=definition,
        serves=_here(db, project, serves),
    )


def show(db: Session, project: UUID, id: UUID) -> InstrumentShown:
    form = _find(db, project, id)
    # The version before its questions. If someone saves in between, a save from here is refused.
    rows = _versions(db, project, id)
    draft = _draft_of(rows)
    return InstrumentShown(
        id=form.id,
        kind=form.kind,  # pyright: ignore[reportArgumentType]
        title=form.title,
        archived_at=form.archived_at,
        draft=_form_draft(db, project, draft) if draft else None,
        published=[_published_line(r) for r in rows if r.status == "published"],
    )


def published(db: Session, project: UUID, id: UUID, number: int) -> PublishedShown:
    _find(db, project, id)
    for row in _versions(db, project, id):
        if row.number == number and row.status == "published":
            definition, serves = content.read(db, row)
            line = _published_line(row).model_dump()
            return PublishedShown(**line, definition=definition, serves=serves)
    raise not_found()


def look_over(db: Session, project: UUID, id: UUID) -> FormCheck:
    """What stops the draft from being published, what is advice, and what the study still needs."""
    form = _find(db, project, id)
    draft = _draft_of(_versions(db, project, id))
    if not draft:
        raise not_found()
    definition, serves = content.read(db, draft)
    found = check(form.kind, definition.as_json())
    parts = research.every(db, project)
    links = [
        (x.from_id, x.to_id) for x in research.links(db, project, parts) if x.status == "confirmed"
    ]
    covered, advice = coverage(definition.as_json(), serves, parts, links)
    problems = [f for f in found if f.stops]
    return FormCheck(
        number=draft.number,
        row_version=draft.row_version,
        can_publish=not problems,
        problems=problems,
        advice=[f for f in found if not f.stops] + advice,
        coverage=covered,
    )


# Changing


def _open(db: Session, project: UUID, id: UUID) -> Instrument:
    form = _find(db, project, id, lock=True)
    if form.archived_at:
        raise Problem(
            *(409, "form_archived", "This form is put away"),
            "A form that is put away cannot change.",
            "Bring it back first.",
        )
    return form


def _add_version(
    db: Session,
    form: Instrument,
    user: UUID,
    number: int,
    definition: FormDefinition,
    serves: Serves,
) -> None:
    row = FormVersion(id=new_id(), project_id=form.project_id, instrument_id=form.id)
    row.number, row.created_by = number, user
    content.set_head(row, definition)
    db.add(row)
    db.flush()
    content.write(db, row, user, definition, serves)


def make(
    db: Session, project: UUID, user: UUID, body: NewInstrument, key: str | None = None
) -> InstrumentShown:
    id = new_id()
    if first := once(db, user, f"form.make:{project}", key, body, id):
        return show(db, project, first)
    count = select(func.count()).select_from(Instrument).where(Instrument.project_id == project)
    if (db.scalar(count) or 0) >= MOST_FORMS:
        raise Problem(409, "too_many_forms", "This study has too many forms")
    form = Instrument(id=id, project_id=project, created_by=user, kind=body.kind, title=body.title)
    db.add(form)
    db.flush()
    _add_version(db, form, user, 1, starter(body.kind) if body.starter else FormDefinition(), {})
    write_down(db, "form.made", actor=user, project=project, target=("instrument", id))
    return show(db, project, id)


def _refuse_what_cannot_be_saved(kind: str, definition: FormDefinition) -> None:
    for one in check(kind, definition.as_json()):
        if one.code in CANNOT_BE_SAVED:
            raise Problem(422, one.code, "This form cannot be saved yet", one.text)


def _own_parts(db: Session, project: UUID, draft: FormVersion, body: DraftText) -> Serves:
    """A part that was removed from the study while the form was open is left out, so that the
    rest is still saved. Any other part that is not in this study is refused."""
    if set(body.serves) - content.keys(body.definition):
        raise Problem(422, "unknown_question", "This form has no such question")
    asked = {id for ids in body.serves.values() for id in ids}
    if not asked:
        return {}
    known = {p.id for p in research.every(db, project) if p.kind in SERVED}
    had = {id for ids in content.served(db, draft).values() for id in ids}
    if asked - known - had:
        raise Problem(
            *(404, "part_not_found", "A part of the study was not found"),
            "A question serves something that is not in this study any more.",
            "Choose again what the question is for.",
        )
    kept = {k: [i for i in dict.fromkeys(ids) if i in known] for k, ids in body.serves.items()}
    return {key: ids for key, ids in kept.items() if ids}


def save(
    db: Session, project: UUID, user: UUID, id: UUID, body: DraftText, version: int
) -> InstrumentShown:
    """The whole draft at once. `version` is the one the researcher was looking at."""
    form = _open(db, project, id)
    draft = _draft_of(_versions(db, project, id))
    if not draft:
        raise Problem(
            *(409, "no_draft", "This form is published"),
            "A published version cannot change.",
            "Start a new version.",
        )
    if draft.row_version != version:
        raise changed_elsewhere()
    _refuse_what_cannot_be_saved(form.kind, body.definition)
    serves = _own_parts(db, project, draft, body)
    form.title = body.title
    content.set_head(draft, body.definition)
    draft.updated_at = func.now()  # So that a change of the questions alone counts as one too.
    db.flush()
    db.refresh(draft)
    content.write(db, draft, user, body.definition, serves)
    return show(db, project, id)


def start_again(
    db: Session, project: UUID, user: UUID, id: UUID, key: str | None = None
) -> InstrumentShown:
    """A new draft that begins as a copy of the newest published version."""
    if once(db, user, f"form.draft:{id}", key, Body(), id):
        return show(db, project, id)
    form = _open(db, project, id)
    rows = _versions(db, project, id)
    if _draft_of(rows):
        raise Problem(409, "draft_waiting", "There is already a draft", "", "Finish that one.")
    definition, serves = content.read(db, rows[0])
    number = rows[0].number + 1
    _add_version(db, form, user, number, definition, _here(db, project, serves))
    write_down(db, "form.draft_started", actor=user, project=project, target=("instrument", id))
    return show(db, project, id)


def put_away(db: Session, project: UUID, user: UUID, id: UUID, *, away: bool) -> InstrumentShown:
    """Nothing is deleted. Doing it twice changes nothing."""
    form = _find(db, project, id, lock=True)
    if bool(form.archived_at) != away:
        form.archived_at = func.now() if away else None
        db.flush()
        db.refresh(form)
        action = "form.archived" if away else "form.brought_back"
        write_down(db, action, actor=user, project=project, target=("instrument", id))
    return show(db, project, id)


# Publishing


def checksum(definition: dict[str, Any]) -> bytes:
    """Anybody can work it out again from the definition that is served."""
    text = json.dumps(definition, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return sha256(text.encode()).digest()


def _stopped(problems: Sequence[Finding]) -> Problem:
    more = len(problems) - 1
    text = problems[0].text + (f" There is more to put right: {more}." if more else "")
    return Problem(409, "form_not_ready", "The form is not ready", text, "Put this right first.")


def publish(
    db: Session, project: UUID, user: UUID, id: UUID, number: int, version: int
) -> InstrumentShown:
    form = _find(db, project, id, lock=True)
    row = next((r for r in _versions(db, project, id) if r.number == number), None)
    if not row:
        raise not_found()
    if row.status == "published":
        # A second click, or the same request sent again. Publishing added one to the version.
        if row.row_version == version + 1:
            return show(db, project, id)
        raise changed_elsewhere()
    if row.row_version != version:
        raise changed_elsewhere()
    form = _open(db, project, id)
    definition, _ = content.read(db, row)
    if problems := [f for f in check(form.kind, definition.as_json()) if f.stops]:
        raise _stopped(problems)
    row.definition_sha256 = checksum(definition.as_json())
    row.status, row.published_by, row.published_at = "published", user, func.now()
    db.flush()
    db.refresh(row)
    target = ("instrument_version", row.id)
    write_down(db, "form.published", actor=user, project=project, target=target)
    return show(db, project, id)


# For field work


@dataclass(frozen=True)
class Published:
    """One published version, without its questions."""

    id: UUID
    instrument_id: UUID
    number: int
    title: str
    kind: str
    checksum: str
    open: bool
    """False once the form is put away."""


@dataclass(frozen=True)
class FieldForm:
    version: Published
    definition: dict[str, Any]
    """What look() reads."""
    questions: dict[str, UUID]
    """The ID of each question, by its key."""


def versions(db: Session, project: UUID, ids: Iterable[UUID] | None = None) -> list[Published]:
    """Every published version of this study, or only these."""
    query = select(FormVersion, Instrument).join(
        Instrument,
        (Instrument.project_id == FormVersion.project_id)
        & (Instrument.id == FormVersion.instrument_id),
    )
    query = query.where(FormVersion.project_id == project, FormVersion.status == "published")
    if ids is not None:
        query = query.where(FormVersion.id.in_(set(ids)))
    newest = (FormVersion.instrument_id.desc(), FormVersion.number.desc())
    return [
        Published(
            id=row.id,
            instrument_id=form.id,
            number=row.number,
            title=form.title,
            kind=form.kind,
            checksum=(row.definition_sha256 or b"").hex(),
            open=not (form.archived_at or row.retired_at),
        )
        for row, form in db.execute(query.order_by(*newest))
    ]


def identifying_keys(db: Session, project: UUID, form: UUID) -> set[str]:
    """Every question that at least one published version of this form marks as identifying."""
    query = select(FormQuestion.question_key).join(
        FormVersion,
        (FormVersion.project_id == FormQuestion.project_id)
        & (FormVersion.id == FormQuestion.version_id),
    )
    query = query.where(
        *(FormQuestion.project_id == project, FormQuestion.is_identifier),
        *(FormVersion.instrument_id == form, FormVersion.status == "published"),
    )
    return set(db.scalars(query))


def pieces(db: Session, project: UUID, form: UUID) -> int:
    """Questions and choices in all published versions of a form."""
    those = select(FormVersion.id).where(
        *(FormVersion.project_id == project, FormVersion.instrument_id == form),
        FormVersion.status == "published",
    )
    return sum(
        db.scalar(
            select(func.count())
            .select_from(table)
            .where(table.project_id == project, table.version_id.in_(those))
        )
        or 0
        for table in (FormQuestion, ChoiceOption)
    )


def for_field(db: Session, project: UUID, id: UUID) -> FieldForm:
    """A published version with its questions, by the ID of the version."""
    found = versions(db, project, [id])
    row = db.scalar(
        select(FormVersion).where(FormVersion.project_id == project, FormVersion.id == id)
    )
    if not found or not row:
        raise not_found()
    keys = select(FormQuestion.question_key, FormQuestion.id)
    keys = keys.where(FormQuestion.project_id == project, FormQuestion.version_id == id)
    definition, _ = content.read(db, row)
    return FieldForm(
        found[0], definition.as_json(), {r.question_key: r.id for r in db.execute(keys)}
    )


@dataclass(frozen=True)
class Asked:
    key: str
    type: str
    identifying: bool


def questions(db: Session, project: UUID, ids: Iterable[UUID]) -> dict[UUID, Asked]:
    query = select(FormQuestion).where(FormQuestion.project_id == project)
    return {
        q.id: Asked(q.question_key, q.question_type, q.is_identifier)
        for q in db.scalars(query.where(FormQuestion.id.in_(set(ids))))
    }
