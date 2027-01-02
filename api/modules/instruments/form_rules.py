"""What a filled-in form means: which questions are asked, what is worked out, and what is wrong.

The phone gives the same answers with no internet, from web/lib/form-rules.ts. Both must pass every
case in form-cases.json, so a change here is a change there and a new case.

A question may look only at what stands before it, so one pass from top to bottom is enough.
"""

import math
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any, TypeGuard

Json = Any
MOST = 2**53 - 1
"""The largest whole number that a phone can hold exactly."""
BLANK = " \t\n\r\u00a0"
"""Named, because each language has its own idea of what an empty letter is."""
FORMATS = {
    "digits": re.compile(r"[0-9]+"),
    "letters_digits": re.compile(r"[A-Za-z0-9]+"),
    "phone": re.compile(r"\+?[0-9]{9,15}"),
}
NUMBERS = ("integer", "decimal", "rating", "calculated")
TEXTS = ("short_text", "long_text")
MEDIA = ("image", "audio", "file")
_DATE = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})")
_TIME = re.compile(r"([01][0-9]|2[0-3]):[0-5][0-9]")
_SHA = re.compile(r"[0-9a-f]{64}")


@dataclass
class Seen:
    visible: list[str] = field(default_factory=list[str])
    """The questions to ask, such as "age", or "children[0].age" inside a group."""
    values: dict[str, Json] = field(default_factory=dict[str, Json])
    """What is kept: nothing that was not asked, and every answer that was worked out."""
    faults: list[dict[str, Json]] = field(default_factory=list[dict[str, Json]])
    """An answer with a fault is kept too. Nobody throws away what a person said."""


def look(form: Mapping[str, Json], answers: Json, consent: bool | None, today: str) -> Seen:
    """`today` is a date by the clock of whoever collects."""
    out = Seen()
    if form.get("requires_consent") and consent is not True:
        if consent is None:
            out.faults.append({"key": "", "what": "consent"})
        return out  # Without a yes, no answer is kept.
    given = answers if _fields(answers) else {}
    scope: dict[str, Json] = {}
    known: set[str] = set()
    for section in form["sections"]:
        shown = holds(section.get("relevance"), scope)
        for question in section["questions"]:
            known.add(question["key"])
            if shown and holds(question.get("relevance"), scope):
                _one(question, given, scope, out, today, "", None)
            else:
                scope.pop(question["key"], None)
    for key in given:
        if key not in known:
            out.faults.append({"key": key, "what": "unknown"})
    return out


def _one(
    question: Mapping[str, Json],
    given: Mapping[str, Json],
    scope: dict[str, Json],
    out: Seen,
    today: str,
    where: str,
    row: int | None,
) -> None:
    """Writes the answer into `scope`, where the questions after it can see it."""
    key, kind = question["key"], question["type"]
    out.visible.append(where + key)

    def fault(what: str) -> None:
        out.faults.append({"key": key, "what": what} | ({} if row is None else {"row": row}))

    target = out.values if row is None else scope["\0row"]
    if kind == "calculated":
        value = _whole(worked_out(question["calculation"], scope, today))
        if isinstance(value, str) or value is None:
            if question.get("required"):
                fault("required")
            return
        target[key] = scope[key] = value
        return
    value = given.get(key)
    if _empty(value):
        if question.get("required"):
            fault("required")
        elif kind == "repeat_group":  # "At least one" is not met by none.
            _size(question, 0, "too_few", "too_many", fault, "min", "max")
        if kind == "repeat_group":
            scope[key] = []
        return
    if kind == "repeat_group":
        if not _list(value):
            target[key], scope[key] = value, []
            return fault("type")
        target[key], scope[key] = _rows(question, value, scope, out, today)
        _size(question, len(value), "too_few", "too_many", fault, "min", "max")
        return
    if not _is(kind, value):
        target[key] = value  # Kept, but no rule can count on it.
        return fault("type")
    value = _whole(value)
    target[key] = scope[key] = value
    for what in _wrong(question, kind, value, today):
        fault(what)


def _rows(
    group: Mapping[str, Json], rows: list[Json], scope: dict[str, Json], out: Seen, today: str
) -> tuple[list[Json], list[Json]]:
    """The rows as they are kept, and as a total sees them. There, what was not asked is 0."""
    kept: list[Json] = []
    counted: list[Json] = []
    children = {q["key"] for q in group["questions"]}
    for n, row in enumerate(rows):
        if not _fields(row):
            kept.append(row)
            counted.append({})
            out.faults.append({"key": group["key"], "what": "type", "row": n})
            continue
        inside: dict[str, Json] = {**scope, "\0row": {}}
        skipped: dict[str, Json] = {}
        for question in group["questions"]:
            if holds(question.get("relevance"), inside):
                _one(question, row, inside, out, today, f"{group['key']}[{n}].", n)
            else:
                skipped[question["key"]] = 0
        for key in row:
            if key not in children:
                out.faults.append({"key": key, "what": "unknown", "row": n})
        kept.append(inside["\0row"])
        counted.append(inside["\0row"] | skipped)
    return kept, counted


# One answer


def _list(value: Json) -> TypeGuard[list[Json]]:
    return isinstance(value, list)


def _fields(value: Json) -> TypeGuard[dict[str, Json]]:
    return isinstance(value, dict)


def _empty(value: Json) -> bool:
    if isinstance(value, str):
        return not value.strip(BLANK)
    return value is None or value == []


def _number(value: Json) -> TypeGuard[int | float]:
    return not isinstance(value, bool) and isinstance(value, int | float) and abs(value) <= MOST


def _whole(value: Json) -> Json:
    """5.0 becomes 5, because a phone knows no difference."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _is(kind: str, value: Json) -> bool:
    if kind in ("integer", "rating"):
        return _number(value) and value == math.floor(value)
    if kind == "decimal":
        return _number(value)
    if kind in ("yes_no", "consent"):
        return isinstance(value, bool)
    if kind == "multiple_select":
        return _list(value) and all(isinstance(v, str) for v in value)
    if kind == "location":
        return _place(value)
    if not isinstance(value, str):
        return False
    if kind == "date":
        return is_date(value)
    if kind == "time":
        return bool(_TIME.fullmatch(value))
    if kind in MEDIA:
        return bool(_SHA.fullmatch(value))
    return kind in (*TEXTS, "single_select")


def _place(value: Json) -> bool:
    if not _fields(value) or not {"lat", "lon"} <= set(value) <= {"lat", "lon", "within"}:
        return False
    if not all(_number(v) for v in value.values()):
        return False
    return abs(value["lat"]) <= 90 and abs(value["lon"]) <= 180 and value.get("within", 0) >= 0


def is_date(value: str) -> bool:
    if not (found := _DATE.fullmatch(value)):
        return False
    year, month, day = (int(part) for part in found.groups())
    if year < 1 or not 1 <= month <= 12:
        return False
    leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
    days = [31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    return 1 <= day <= days[month - 1]


def _wrong(question: Mapping[str, Json], kind: str, value: Json, today: str) -> Iterator[str]:
    limits: dict[str, Json] = question.get("constraints") or {}
    if kind in ("integer", "decimal", "rating", "date", "time"):
        if limits.get("min") is not None and value < limits["min"]:
            yield "min"
        if limits.get("max") is not None and value > limits["max"]:
            yield "max"
        if kind == "date" and limits.get("not_future") and value > today:
            yield "future"
    elif kind in TEXTS:
        found: list[str] = []
        _size(
            question, len(value), "too_short", "too_long", found.append, "min_length", "max_length"
        )
        yield from found
        if limits.get("format") and not FORMATS[limits["format"]].fullmatch(value):
            yield "format"
    elif kind == "single_select":
        if value not in {o["value"] for o in question["options"]}:
            yield "choice"
    elif kind == "multiple_select":
        if len(set(value)) < len(value) or not set(value) <= {
            o["value"] for o in question["options"]
        }:
            yield "choice"
        found = []
        _size(question, len(value), "too_few", "too_many", found.append, "min", "max")
        yield from found


def _size(
    question: Mapping[str, Json], size: int, few: str, many: str, say: Any, least: str, most: str
) -> None:
    limits: dict[str, Json] = question.get("constraints") or {}
    if limits.get(least) is not None and size < limits[least]:
        say(few)
    if limits.get(most) is not None and size > limits[most]:
        say(many)


# When a question is asked


def holds(rule: Json, scope: Mapping[str, Json]) -> bool:
    """Of a question without an answer, only "not_answered" is true. So "is not male" is false for
    someone who did not say."""
    if rule is None:
        return True
    if "all" in rule:
        return all(holds(r, scope) for r in rule["all"])
    if "any" in rule:
        return any(holds(r, scope) for r in rule["any"])
    if "not" in rule:
        return not holds(rule["not"], scope)
    answer, how, value = scope.get(rule["question"]), rule["is"], rule.get("value")
    if answer is None or answer == []:
        return how == "not_answered"
    if how in ("answered", "not_answered"):
        return how == "answered"
    if how == "includes":
        return _list(answer) and value in answer
    if not _alike(answer, value):
        return False
    match how:
        case "equals":
            return answer == value
        case "not_equals":
            return answer != value
        case "above":
            return answer > value
        case "at_least":
            return answer >= value
        case "below":
            return answer < value
        case _:
            return answer <= value


def _alike(one: Json, other: Json) -> bool:
    """In Python, True is also 1. On a phone it is not."""
    if isinstance(one, bool) or isinstance(other, bool):
        return isinstance(one, bool) and isinstance(other, bool)
    if isinstance(one, str):
        return isinstance(other, str)
    return _number(one) and _number(other)


# What is worked out


def worked_out(sum_: Json, scope: Mapping[str, Json], today: str) -> float | str | None:
    """None as soon as something is missing. A total of what is there would be a wrong total."""
    [(how, inside)] = sum_.items()
    if how == "number":
        return float(inside)
    if how == "today":
        return today
    if how == "answer":
        value = scope.get(inside)
        if isinstance(value, str) or _number(value):
            return value if isinstance(value, str) else float(value)
        return None
    if how in ("count_of", "sum_of"):
        return _over_rows(how, inside, scope)
    if how == "round":
        value = worked_out(inside[0], scope, today)
        return _rounded(value, inside[1]) if isinstance(value, float) else None
    parts = [worked_out(one, scope, today) for one in inside]
    if how == "years_between":
        return _years(*parts)
    total: float | None = None
    for part in parts:
        if not isinstance(part, float):
            return None
        if total is None:
            total = part
        elif how == "add":
            total += part
        elif how == "subtract":
            total -= part
        elif how == "multiply":
            total *= part
        elif not part:
            return None
        else:
            total /= part
    return total if _number(total) else None


def _over_rows(how: str, inside: Json, scope: Mapping[str, Json]) -> float | None:
    rows = scope.get(inside if how == "count_of" else inside[0])
    if not _list(rows):
        return None
    if how == "count_of":
        return float(len(rows))
    total = 0.0
    for row in rows:
        if not _number(value := row.get(inside[1])):
            return None
        total += float(value)
    return total if _number(total) else None


def _rounded(value: float, places: int) -> float | None:
    """Halves go away from zero, as people learn it. Python and phones round halves differently."""
    big = abs(value) * float(10**places) + 0.5
    if not math.isfinite(big):
        return None
    done = float(math.floor(big)) / float(10**places)
    return -done if value < 0 and done else done


def _years(first: Json, last: Json) -> float | None:
    """Whole years, such as an age."""
    if not (isinstance(first, str) and isinstance(last, str) and is_date(first) and is_date(last)):
        return None
    if last < first:
        return None
    return float(int(last[:4]) - int(first[:4]) - (last[5:] < first[5:]))
