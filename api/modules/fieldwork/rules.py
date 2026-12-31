"""What becomes of the text that a phone sent: which answers are kept, where, and what is marked.

No rule here loses anything. If the clean answers do not hold all that was sent, the whole text is
kept too, encrypted. Only without a yes to a form that asks for consent is nothing kept.
"""

import json
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from hashlib import sha256
from math import isfinite
from typing import Any, TypeGuard
from uuid import UUID

from modules.fieldwork.limits import MOST_ANSWERS_IN_GROUPS, MOST_FAULTS, MOST_FILES_IN_RECORD
from modules.instruments.service import (
    BLANK,
    MEDIA,
    MOST_ROWS,
    STUDY_NUMBER,
    FieldForm,
    look,
)

Json = Any


def _list(value: Json) -> TypeGuard[list[Json]]:
    return isinstance(value, list)


def _fields(value: Json) -> TypeGuard[dict[str, Json]]:
    return isinstance(value, dict)


UNKEEPABLE = re.compile("[\x00\ud800-\udfff]")
"""Postgres can hold none of these letters."""
SHA = re.compile(r"[0-9a-f]{64}")
DEEPEST = 8
YEARS = range(2000, 2101)
LONGEST_NUMBER = 200
FIELDS = {"id", "form", "consent", "answers", "started_at", "completed_at", "app_version"}


class Damaged(ValueError):
    """The text is not what the phone stored, or not a record at all."""


@dataclass
class Sent:
    """What the text says, before any form rule."""

    id: UUID
    form: UUID
    consent: bool | None
    answers: dict[str, Json]
    started_at: datetime | None
    completed_at: datetime | None
    app_version: str | None
    faults: list[dict[str, Json]]
    odd: bool
    """It holds something that has no place of its own."""


@dataclass
class Kept:
    answers: dict[str, Json] = field(default_factory=dict[str, Json])
    identifiers: dict[UUID, Json] = field(default_factory=dict[UUID, Json])
    """By question. Inside a repeat group: a list of [row, answer]."""
    media: set[tuple[UUID, str]] = field(default_factory=set[tuple[UUID, str]])
    """The question, and the SHA-256 of the file."""
    faults: list[dict[str, Json]] = field(default_factory=list[dict[str, Json]])
    record_number: str | None = None
    consent: bool | None = None
    whole_text: bool = False
    """Keep the text as it was sent too, encrypted."""


# Reading


def read(text: str, digest: str) -> Sent:
    """Checks the text first, and only then reads it."""
    try:
        if sha256(text.encode()).hexdigest() != digest:
            raise Damaged
        twice: list[bool] = []

        def pairs(found: list[tuple[str, Json]]) -> dict[str, Json]:
            made = dict(found)
            if len(made) < len(found):
                twice.append(True)
            return made

        def refuse(_: str) -> None:
            raise Damaged

        found: Json = json.loads(text, object_pairs_hook=pairs, parse_constant=refuse)
        if not _fields(found):
            raise Damaged
        record = found
        id, form = UUID(record["id"]), UUID(record["form"])
    except (ValueError, KeyError, AttributeError, TypeError, RecursionError):
        # Also a letter that has no UTF-8, and a number that is too long to read.
        raise Damaged from None
    faults: list[dict[str, Json]] = []

    def moment(name: str) -> datetime | None:
        made = _moment(record.get(name))
        if record.get(name) is not None and not made:
            faults.append({"key": "", "what": "time"})
        return made

    answers, consent, app = (record.get(n) for n in ("answers", "consent", "app_version"))
    if not _fields(answers):
        faults.append({"key": "", "what": "type"})
    started, completed = moment("started_at"), moment("completed_at")
    good_app = isinstance(app, str) and len(app) <= 50 and not UNKEEPABLE.search(app)
    odd = bool(faults or twice or set(record) - FIELDS or (app is not None and not good_app))
    odd = odd or not (consent is None or isinstance(consent, bool))
    return Sent(
        id=id,
        form=form,
        consent=consent if isinstance(consent, bool) else None,
        answers=answers if _fields(answers) else {},
        started_at=started,
        completed_at=completed,
        app_version=app if good_app else None,
        faults=faults,
        odd=odd,
    )


def _moment(value: Json) -> datetime | None:
    """With its distance from UTC. Without that, nobody knows when it was."""
    try:
        found = datetime.fromisoformat(value)
    except (ValueError, TypeError):
        return None
    return found if found.tzinfo and found.year in YEARS else None


# Sorting


def sort_out(form: FieldForm, sent: Sent, now: datetime | None = None) -> Kept:
    asks = bool(form.definition.get("requires_consent"))
    if sent.consent is False or (asks and sent.consent is None):
        # Someone who did not say yes. Even if the phone sent answers, none of them is kept.
        missing = [{"key": "", "what": "consent"}] if sent.consent is None else []
        return Kept(consent=sent.consent, faults=missing)
    out = Kept(consent=sent.consent, faults=list(sent.faults), whole_text=sent.odd)
    given: dict[str, Json] = {}
    for key, value in sent.answers.items():
        clean = _Clean()
        given[key] = clean.value(value)
        if clean.lost:
            out.whole_text = True
            # The key of a question that the form does not have could itself be private.
            out.faults.append({"key": key if key in form.questions else "", "what": "letter"})
    if _too_big(form, given):
        # Not looked at, but not lost: all of it is in the text.
        big = {"key": "", "what": "too_big"}
        return Kept(consent=sent.consent, faults=[big], whole_text=True)
    # The date where the record was made, which is not always the date in UTC.
    today = (sent.completed_at or now or datetime.now(UTC)).date().isoformat()
    seen = look(form.definition, given, sent.consent, today)
    out.faults += [f for f in seen.faults if f["what"] != "unknown"]
    if len(seen.faults) > sum(f["what"] != "unknown" for f in seen.faults):
        out.faults.append({"key": "", "what": "unknown"})
        out.whole_text = True
    out.answers = seen.values
    if not out.whole_text and not _holds_all(given, seen.values):
        out.faults.append({"key": "", "what": "left_out"})  # Such as an answer that was not asked.
        out.whole_text = True
    _find_media(form, out)
    if len(out.media) > MOST_FILES_IN_RECORD:
        big = {"key": "", "what": "too_big"}
        return Kept(consent=sent.consent, faults=[big], whole_text=True)
    _put_apart(form, out)
    if len(out.faults) > MOST_FAULTS:
        out.faults[MOST_FAULTS:] = [{"key": "", "what": "more"}]
    if form.version.kind == "record_extraction":
        out.record_number = _number(out.answers.get(STUDY_NUMBER))
    return out


def _too_big(form: FieldForm, given: Mapping[str, Json]) -> bool:
    total = 0
    for question in _questions(form):
        rows = given.get(question["key"])
        if question["type"] == "repeat_group" and _list(rows):
            total += len(rows) * len(question["questions"])
            if len(rows) > MOST_ROWS or total > MOST_ANSWERS_IN_GROUPS:
                return True
    return False


class _Clean:
    """Takes out what the database cannot hold."""

    def __init__(self) -> None:
        self.lost = False

    def value(self, one: Json, depth: int = 0) -> Json:
        if isinstance(one, str):
            kept = UNKEEPABLE.sub("", one)
            self.lost = self.lost or kept != one
            return kept
        if depth > DEEPEST or (isinstance(one, float) and not isfinite(one)):
            self.lost = True
            return None
        if _list(one):
            return [self.value(v, depth + 1) for v in one]
        if _fields(one):
            made: dict[str, Json] = {}
            for key, value in one.items():
                if UNKEEPABLE.search(key):
                    self.lost = True  # Without the letter, it could be the name of another one.
                else:
                    made[key] = self.value(value, depth + 1)
            return made
        return one


def _holds_all(given: Json, kept: Json) -> bool:
    """Whether everything that was sent is in what is kept. What was worked out may be added."""
    if given is None or given == [] or (isinstance(given, str) and not given.strip(BLANK)):
        return kept is None or kept == given
    if _fields(given):
        return _fields(kept) and all(
            _holds_all(value, kept.get(key)) for key, value in given.items()
        )
    if _list(given):
        if not _list(kept) or len(kept) != len(given):
            return False
        return all(_holds_all(a, b) for a, b in zip(given, kept, strict=True))
    if isinstance(given, bool) or isinstance(kept, bool):
        return given is kept
    return given == kept


def _questions(form: FieldForm) -> Iterator[Mapping[str, Json]]:
    for section in form.definition["sections"]:
        yield from section["questions"]


def _find_media(form: FieldForm, out: Kept) -> None:
    def note(question: Mapping[str, Json], value: Json) -> None:
        if question["type"] in MEDIA and isinstance(value, str) and SHA.fullmatch(value):
            out.media.add((form.questions[question["key"]], value))

    for question in _questions(form):
        value = out.answers.get(question["key"])
        note(question, value)
        for row in value if question["type"] == "repeat_group" and _list(value) else ():
            for child in question["questions"] if _fields(row) else ():
                note(child, row.get(child["key"]))


def _put_apart(form: FieldForm, out: Kept) -> None:
    """Moves every answer that says who a person is out of the answers."""
    for question in _questions(form):
        key = question["key"]
        if key not in out.answers:
            continue
        if question.get("identifier"):
            out.identifiers[form.questions[key]] = out.answers.pop(key)
        names = [q["key"] for q in question.get("questions", ()) if q.get("identifier")]
        if question["type"] != "repeat_group" or not names:
            continue
        rows: Json = out.answers[key]
        if not _list(rows) or not all(_fields(row) for row in rows):
            # Nobody can say where the names are in it, so all of it is only in the whole text.
            del out.answers[key]
            out.whole_text = True
            continue
        for name in names:
            apart = [[n, row.pop(name)] for n, row in enumerate(rows) if name in row]
            if apart:
                out.identifiers[form.questions[name]] = apart


def _number(value: Json) -> str | None:
    if isinstance(value, bool) or not isinstance(value, str | int):
        return None
    text = str(value).strip(BLANK)
    return text if 0 < len(text) <= LONGEST_NUMBER else None
