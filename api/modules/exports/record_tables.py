"""Field records as tables: which columns there are, and what stands in each row.

All versions of a form share one table. Its columns stand in the order of the newest version, and
those that only an older one had come last. A question is known by its short name.
"""

import json
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, TypeGuard
from uuid import UUID

from modules.exports.table_files import Cell
from modules.fieldwork.service import STUDY_TIME, OneRecord
from modules.instruments.service import FieldForm

Json = Any
RECORDS, CODE_BOOK, GROUP = "records", "code-book", "group-"
PLACE = ("lat", "lon", "within")
ABOUT = {
    "_id": "The ID of the record. Every table has it, so that rows can be joined.",
    "_copy_of": "Another copy with this ID arrived first, with other answers.",
    "_version": "The version of the form.",
    "_operator": "The number of the operator, as in the list of operators.",
    "_state": "new, review (something is marked), conflict (two copies), accepted, flagged or "
    "set_aside.",
    "_started_at": "By the clock of the phone, in Tanzanian time.",
    "_completed_at": "By the clock of the phone, in Tanzanian time.",
    "_received_at": "When it reached BRAINS, in Tanzanian time.",
    "_study_number": "The number of a patient file.",
    "_consent": "1 = agreed, 0 = refused, so there are no answers. Empty = the form did not ask, "
    "or the phone did not say.",
    "_late": "1 = it arrived after the operator or the phone was stopped.",
    "_incomplete": "1 = more was sent than this row shows. BRAINS keeps all of it: open the record "
    "there to read it.",
    "_faults": "What was marked, and in which row of a group. too_big = more rows or files than a "
    "record can have, so none of its answers are here. more = there are more faults.",
    "_misfits": "Answers that fit no column, such as a choice that the form does not have.",
}
"""No short name of a question begins with _, so these can never be mistaken for one."""
ROW = "_row"
ABOUT_ROW = "Which row of the group it is. The first is 1."


def _list(value: Json) -> TypeGuard[list[Json]]:
    return isinstance(value, list)


def _fields(value: Json) -> TypeGuard[dict[str, Json]]:
    return isinstance(value, dict)


def _json(value: Json) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _parts(question: Mapping[str, Json]) -> tuple[str | None, ...]:
    """What gets a column of its own. None is the answer as a whole."""
    if question["type"] == "multiple_select":
        return tuple(o["value"] for o in question["options"])
    return PLACE if question["type"] == "location" else (None,)


@dataclass
class Table:
    name: str
    group: str
    """The short name of the repeat group. Empty for the records themselves."""
    columns: list[str]
    places: dict[tuple[str, str | None], int] = field(
        default_factory=dict[tuple[str, str | None], int]
    )
    """The column of each question, and of each of its parts."""
    _used: set[str] = field(default_factory=set[str])

    def __post_init__(self) -> None:
        self._used = {name.casefold() for name in self.columns}

    def add(self, key: str, part: str | None) -> None:
        if (key, part) in self.places:
            return
        wanted = key if part is None else f"{key}/{part}"
        name, n = wanted, 1
        while name.casefold() in self._used:  # Two choices that differ only by case.
            name, n = f"{wanted}~{n + 1}", n + 1
        self.places[key, part] = len(self.columns)
        self.columns.append(name)
        self._used.add(name.casefold())


@dataclass(frozen=True)
class _Asked:
    """One question of one version."""

    key: str
    type: str
    id: UUID
    apart: bool
    """Its answers are kept with the names."""
    columns: dict[str | None, int]
    labels: dict[str, str]


@dataclass
class _Version:
    number: int
    asked: list[_Asked] = field(default_factory=list[_Asked])
    groups: dict[str, list[_Asked]] = field(default_factory=dict[str, list[_Asked]])


class Layout:
    """`forms` are the versions, the newest first. With a language, choices are shown in words."""

    def __init__(
        self, forms: Sequence[FieldForm], *, language: str | None = None, identifying: bool = False
    ) -> None:
        self.forms, self.identifying = forms, identifying
        every = [q for form in forms for q in _questions(form)]
        every += [child for q in every for child in q.get("questions", ())]
        # If one version calls a question identifying, its answers in all of them are.
        self.names = {q["key"] for q in every if q.get("identifier")}
        self.hidden: set[str] = set() if identifying else self.names
        self.tables = [Table(RECORDS, "", list(ABOUT))]
        self._of_group: dict[str, int] = {}
        left_out: set[tuple[str, str, str | None]] = set()

        def place(table: Table, question: Mapping[str, Json]) -> None:
            for part in _parts(question):
                if question["key"] in self.hidden:
                    left_out.add((table.group, question["key"], part))
                else:
                    table.add(question["key"], part)

        for form in forms:
            for question in _questions(form):
                key = question["key"]
                if question["type"] != "repeat_group":
                    place(self.tables[0], question)
                    continue
                if key not in self._of_group:
                    self._of_group[key] = len(self.tables)
                    self.tables.append(Table(f"{GROUP}{key}", key, ["_id", ROW]))
                for child in question["questions"]:
                    place(self.tables[self._of_group[key]], child)
        self.left_out = len(left_out)
        """Columns with identifying answers that are not in the file."""
        self._versions = {f.version.id: self._version(f, language) for f in forms}

    def questions_apart(self) -> set[UUID]:
        """Whose answers must be read from where the names are kept."""
        every = [
            one
            for version in self._versions.values()
            for asked in (version.asked, *version.groups.values())
            for one in asked
        ]
        return {one.id for one in every if one.apart}

    def _version(self, form: FieldForm, language: str | None) -> _Version:
        out = _Version(form.version.number)

        def asked(question: Mapping[str, Json], table: Table) -> list[_Asked]:
            key = question["key"]
            if key in self.hidden:
                return []
            labels: dict[str, str] = {}
            if language and question["type"] == "single_select":
                labels = {o["value"]: o["label"].get(language) or "" for o in question["options"]}
            return [
                _Asked(
                    key=key,
                    type=question["type"],
                    id=form.questions[key],
                    apart=bool(question.get("identifier")),
                    columns={part: table.places[key, part] for part in _parts(question)},
                    labels={value: label for value, label in labels.items() if label},
                )
            ]

        for question in _questions(form):
            if question["type"] == "repeat_group":
                table = self.tables[self._of_group[question["key"]]]
                out.groups[question["key"]] = [
                    one for child in question["questions"] for one in asked(child, table)
                ]
            else:
                out.asked += asked(question, self.tables[0])
        return out

    # Rows

    def rows(self, record: OneRecord, operator: int) -> list[tuple[int, list[Cell]]]:
        """Each with the place of its table in `tables`. The record itself comes first."""
        version, misfits = self._versions[record.version], dict[str, Json]()
        id = str(record.id)
        main: list[Cell] = [None] * len(self.tables[0].columns)
        for one in version.asked:
            value = record.names.get(one.id) if one.apart else record.answers.get(one.key)
            _fill(main, one, value, one.key, misfits)
        out = [(0, main)]
        for group, asked in version.groups.items():
            at = self._of_group[group]
            for n, row in enumerate(self._group(record, group, asked, misfits), 1):
                cells: list[Cell] = [None] * len(self.tables[at].columns)
                cells[0], cells[1] = id, n
                for one in asked:
                    _fill(cells, one, row.get(one.key), f"{group}[{n}].{one.key}", misfits)
                out.append((at, cells))
        main[: len(ABOUT)] = [
            id,
            str(record.copy_of) if record.copy_of else None,
            version.number,
            operator,
            record.state,
            _moment(record.started_at),
            _moment(record.completed_at),
            _moment(record.received_at),
            record.record_number,
            None if record.consent is None else int(record.consent),
            int(record.late),
            int(record.incomplete),
            "; ".join(_fault(f) for f in record.faults) or None,
            _json(misfits) if misfits else None,
        ]
        return out

    def _group(
        self, record: OneRecord, group: str, asked: Sequence[_Asked], misfits: dict[str, Json]
    ) -> Iterator[Mapping[str, Json]]:
        rows = record.answers.get(group)
        if rows is None:
            return
        names: dict[int, dict[str, Json]] = {}
        for one in asked:
            for n, value in record.names.get(one.id, ()) if one.apart else ():
                names.setdefault(n, {})[one.key] = value
        if not _list(rows):
            self._odd(group, group, rows, misfits)
            return
        for n, row in enumerate(rows):
            if not _fields(row):
                self._odd(group, f"{group}[{n + 1}]", row, misfits)
            yield (row if _fields(row) else {}) | names.get(n, {})

    def _odd(self, group: str, where: str, value: Json, misfits: dict[str, Json]) -> None:
        """Nobody can say what is in it. If the group asks for names, there may be some."""
        inside = {
            child["key"]
            for form in self.forms
            for q in _questions(form)
            if q["key"] == group
            for child in q.get("questions", ())
        }
        if not inside & self.hidden:
            misfits[where] = value

    # The code book

    def code_book(self) -> list[list[Cell]]:
        """The first row is the header. One row for each question, or more if its words changed."""
        languages = list(dict.fromkeys(x for f in self.forms for x in f.definition["languages"]))
        rows: list[list[Cell]] = [
            [
                *("table", "short_name", "columns", "type", "required"),
                *(f"question_{x}" for x in languages),
                *(f"choices_{x}" for x in languages),
                *("limits", "asked_when", "calculation", "identifying", "left_out"),
                *("versions", "about"),
            ]
        ]
        gap: list[Cell] = [None] * (2 * len(languages) + 7)
        for name, about in ABOUT.items():
            rows.append([RECORDS, name, name, None, None, *gap[:-1], about])
        for table in self.tables[1:]:
            rows.append([table.name, "_id", "_id", None, None, *gap[:-1], ABOUT["_id"]])
            rows.append([table.name, ROW, ROW, None, None, *gap[:-1], ABOUT_ROW])
        versions: dict[str, list[int]] = {}
        found: dict[str, list[Cell]] = {}
        for form in self.forms:
            for table, question, when in self._everything(form):
                row = self._explained(table, question, when, languages)
                versions.setdefault(_json(row), []).append(form.version.number)
                found.setdefault(_json(row), row)
        for signature, row in found.items():
            row[-2] = ", ".join(str(n) for n in sorted(versions[signature]))
            rows.append(row)
        return rows

    def _everything(self, form: FieldForm) -> Iterator[tuple[Table, Mapping[str, Json], Json]]:
        for section in form.definition["sections"]:
            for question in section["questions"]:
                when = [r for r in (section.get("relevance"), question.get("relevance")) if r]
                yield self.tables[0], question, {"all": when} if len(when) > 1 else when
                for child in question.get("questions", ()):
                    table = self.tables[self._of_group[question["key"]]]
                    yield table, child, [r for r in (child.get("relevance"),) if r]

    def _explained(
        self, table: Table, question: Mapping[str, Json], when: Json, languages: Sequence[str]
    ) -> list[Cell]:
        key, about = question["key"], None
        columns = [
            table.columns[table.places[key, part]]
            for part in _parts(question)
            if (key, part) in table.places
        ]
        if question["type"] == "repeat_group":
            columns, about = [], f"Its rows are in the table {GROUP}{key}."
        elif question["type"] in ("yes_no", "consent"):
            about = "1 = yes, 0 = no."
        elif question["type"] == "multiple_select":
            about = "1 = chosen, 0 = not chosen. Empty = not answered, or not a choice then."
        elif question["type"] in ("image", "audio", "file"):
            about = "The SHA-256 of the file. The file itself is not in this export."
        elif question["type"] == "location":
            about = "In degrees, and within how many metres."
        limits, options = question.get("constraints"), question.get("options", ())
        identifying = question["type"] != "repeat_group" and key in self.names
        rule = when[0] if _list(when) and when else when
        return [
            *(table.name, key, ", ".join(columns) or None, question["type"]),
            int(bool(question.get("required"))),
            *(question["label"].get(x) or None for x in languages),
            *(
                "; ".join(f"{o['value']} = {o['label'].get(x, '')}" for o in options) or None
                for x in languages
            ),
            _json(limits) if limits else None,
            _json(rule) if rule else None,
            _json(question["calculation"]) if question.get("calculation") else None,
            int(identifying),
            int(identifying and key in self.hidden),
            *(None, about),
        ]


def _questions(form: FieldForm) -> Iterator[Mapping[str, Json]]:
    for section in form.definition["sections"]:
        yield from section["questions"]


def _moment(value: datetime | None) -> str | None:
    return value.astimezone(STUDY_TIME).isoformat(timespec="seconds") if value else None


def _fault(fault: Mapping[str, Json]) -> str:
    row = f"[{fault['row'] + 1}]" if fault.get("row") is not None else ""
    return f"{fault['key']}{row}: {fault['what']}" if fault["key"] else str(fault["what"])


def _fill(
    row: list[Cell], asked: _Asked, value: Json, where: str, misfits: dict[str, Json]
) -> None:
    if value is None:
        return
    columns, kind = asked.columns, asked.type
    if kind == "multiple_select":
        if not _list(value):
            misfits[where] = value
            return
        for part, at in columns.items():
            row[at] = int(part in value)
        if odd := [v for v in value if not isinstance(v, str) or v not in columns]:
            misfits[where] = odd
    elif kind == "location":
        if not _fields(value) or not all(
            k in columns and isinstance(v, int | float) and not isinstance(v, bool)
            for k, v in value.items()
        ):
            misfits[where] = value
            return
        for part, number in value.items():
            row[columns[part]] = number
    elif isinstance(value, bool) != (kind in ("yes_no", "consent")) or (
        not isinstance(value, bool | int | float | str)
    ):
        misfits[where] = value
    else:
        text = asked.labels.get(value, value) if isinstance(value, str) else value
        row[columns[None]] = int(text) if isinstance(text, bool) else text
