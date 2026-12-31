"""What stops a form from being published, and what is only advice.

It reads the same JSON that look() reads. After this, look() can trust every form.
"""

import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from typing import Any
from uuid import UUID

from modules.instruments.form_rules import BLANK, MOST, TEXTS
from modules.instruments.logic import Logic, Question, Say, Seen, is_answer
from modules.instruments.schemas import Covered, Finding
from modules.research.schemas import ComponentShown

Json = Any
KEY = re.compile("[a-z][a-z0-9_]{0,31}")
STUDY_NUMBER = "study_number"
"""The key that a record extraction form must have. It becomes the number of each record."""
MOST_ROWS = 200
"""In a repeat group. The phone and the server hold to it, whatever the form says."""
MOST_WORK = 100_000
"""Steps to work out all rules and sums of the fullest record. In a repeat group, each is done for
each row."""
CANNOT_BE_SAVED = ("bad_key", "duplicate_key", "duplicate_option")
"""The database refuses these even in a draft."""
LANGUAGES = {"en": "English", "sw": "Swahili"}
RANGE = ("min", "max")
LENGTH = ("min_length", "max_length")
LIMITS: dict[str, tuple[str, ...]] = {
    **dict.fromkeys(("integer", "decimal", "rating", "time"), RANGE),
    **dict.fromkeys(("multiple_select", "repeat_group"), RANGE),
    **dict.fromkeys(TEXTS, (*LENGTH, "format")),
    "date": (*RANGE, "not_future"),
}
IDENTIFYING = re.compile(
    r"\b(names?|surname|phone|telephone|mobile|e-?mail|address|passport|nida|id|identity|"
    r"jina|majina|simu|anwani|barua pepe|pasipoti|kitambulisho)\b"
)
SERVED = ("objective", "question", "hypothesis", "variable")


def _missing(words: Mapping[str, str] | None, language: str) -> bool:
    return not (words or {}).get(language, "").strip(BLANK)


def _short(text: str) -> str:
    return text if len(text) <= 60 else text[:59].rstrip() + "…"


def _every(questions: Iterable[Question], group: str = "") -> Iterator[tuple[Question, str]]:
    for one in questions:
        yield one, group
        yield from _every(one.get("questions", ()), one["key"])


def _steps(rule: Json) -> int:
    """How much work a rule or a sum is."""
    steps, left = 0, [rule]
    while left:
        one = left.pop()
        if isinstance(one, list):
            left += one
        elif isinstance(one, dict):
            steps += MOST_ROWS if "sum_of" in one else 1
            left += one.values()
    return steps


def _work(form: Mapping[str, Json]) -> int:
    total = sum(_steps(s.get("relevance")) for s in form["sections"])
    for question, group in _every(q for s in form["sections"] for q in s["questions"]):
        steps = _steps(question.get("relevance")) + _steps(question.get("calculation"))
        total += steps * (MOST_ROWS if group else 1)
    return total


class _Check:
    def __init__(self, kind: str, form: Mapping[str, Json]) -> None:
        self.kind, self.form = kind, form
        self.languages: list[str] = form["languages"]
        self.out: list[Finding] = []
        everything: dict[str, Question] = {}
        group_of: dict[str, str] = {}
        self.twice: set[str] = set()
        for question, group in _every(q for s in form["sections"] for q in s["questions"]):
            key = question["key"]
            if key in everything:
                self.twice.add(key)
            everything[key] = question
            if group:
                group_of[key] = group
        self.logic = Logic(everything, group_of)

    def _name(self, question: Question) -> str:
        label = str(question["label"].get(self.languages[0], "")).strip(BLANK)
        return f'"{_short(label)}" ({question["key"]})' if label else f'"{question["key"]}"'

    def _about(self, question: Question, *, stops: bool = True) -> Say:
        def say(code: str, text: str) -> None:
            words = f"Question {self._name(question)} {text}"
            self.out.append(Finding(code=code, stops=stops, text=words, key=question["key"]))

        return say

    def _of_form(self, code: str, text: str, *, stops: bool = True) -> None:
        self.out.append(Finding(code=code, stops=stops, text=text))

    def run(self) -> list[Finding]:
        form = self.form
        if form.get("requires_consent"):
            for language in self.languages:
                if _missing(form.get("consent_text"), language):
                    where = LANGUAGES.get(language, language)
                    text = f"The form asks for consent, but the consent text in {where} is empty."
                    self._of_form("consent_missing", text)
        elif form.get("gps_enabled"):
            text = "The form can record a place, but it does not ask for consent first."
            self._of_form("gps_without_consent", text, stops=False)
        if not form["sections"]:
            self._of_form("empty_form", "The form is empty. Add a section with a question.")
        if _work(form) > MOST_WORK:
            text = "The rules and calculations are too much work for a phone. Make them shorter, "
            self._of_form("too_much_work", text + "or move some out of the repeat groups.")
        before: dict[str, Question] = {}
        for number, section in enumerate(form["sections"], 1):
            self._section(number, section, before)
            for question in section["questions"]:
                self._question(question, before, None)
                before[question["key"]] = question
        if self.kind == "record_extraction":
            self._study_number()
        return self.out

    def _section(self, number: int, section: Mapping[str, Json], before: Seen) -> None:
        def say(code: str, text: str) -> None:
            words = f"Section {number} {text}"
            self.out.append(Finding(code=code, stops=True, text=words, section=number))

        for language in self.languages:
            if _missing(section["title"], language):
                where = LANGUAGES.get(language, language)
                say("title_missing", f"has no title in {where}.")
        if not section["questions"]:
            say("empty_section", "has no questions. Add one, or remove the section.")
        self.logic.rule(section.get("relevance"), before, None, say)

    def _question(self, question: Question, before: Seen, group: Question | None) -> None:
        say, key, kind = self._about(question), question["key"], question["type"]
        if not KEY.fullmatch(key):
            text = (
                "needs a short name with small letters, numbers and _, that starts with a letter."
            )
            say("bad_key", text)
        if key in self.twice:
            say("duplicate_key", "has the same short name as another question. Change one.")
        self._words(question, say)
        self._pieces(question, say)
        self._limits(question, say)
        self.logic.rule(question.get("relevance"), before, key, say)
        if kind == "calculated":
            if question.get("calculation"):
                self.logic.sum(question, before, say)
            else:
                say("calculation_missing", "has no calculation yet.")
        if kind == "location" and not self.form.get("gps_enabled"):
            say("gps_off", "records a place, but recording places is off for this form.")
        if kind == "repeat_group":
            if group:
                say("nested_group", "is a repeat group inside another one. Move it out.")
            inner = dict(before)
            for child in question.get("questions", ()):
                self._question(child, inner, question)
                inner[child["key"]] = child

    def _words(self, question: Question, say: Say) -> None:
        for language in self.languages:
            where = LANGUAGES.get(language, language)
            if _missing(question["label"], language):
                say("label_missing", f"has no words in {where}.")
            if question.get("hint") and _missing(question["hint"], language):
                advise = self._about(question, stops=False)
                advise("hint_missing", f"has a hint, but not in {where}.")
            empty = [
                o["value"] for o in question.get("options", ()) if _missing(o["label"], language)
            ]
            if empty:
                some = ", ".join(f'"{_short(v)}"' for v in empty[:3])
                more = f" and {len(empty) - 3} more" if len(empty) > 3 else ""
                say("option_label_missing", f"has choices with no words in {where}: {some}{more}.")
        if question.get("identifier"):
            if question["type"] in ("repeat_group", "consent"):
                say(
                    "identifier_unfit", "cannot be identifying itself. Mark the questions that are."
                )
        elif question["type"] in ("short_text", "long_text", "integer"):
            words = " ".join([question["key"].replace("_", " "), *question["label"].values()])
            if IDENTIFYING.search(words.lower()):
                advise = self._about(question, stops=False)
                text = "seems to ask who a person is. Mark it as identifying, and the answer is"
                advise("looks_identifying", f"{text} locked away from your data.")
        elif question["type"] in ("image", "audio", "file", "location"):
            advise = self._about(question, stops=False)
            text = "can show who a person is, or where they live. If so, mark it as identifying."
            advise("may_identify", text)

    def _pieces(self, question: Question, say: Say) -> None:
        """Each type has its own pieces. One that is left from another type would never be used."""
        kind, options = question["type"], question.get("options", [])
        choose = kind in ("single_select", "multiple_select")
        if choose and not options:
            say("no_options", "has no choices. Add them.")
        elif options and not choose:
            say("not_used", "has choices, but its type does not use them. Remove them.")
        values = [o["value"] for o in options]
        if len(set(values)) < len(values):
            say("duplicate_option", "has the same value for two choices. Change one.")
        if any(not v.strip(BLANK) for v in values):
            say("option_missing", "has a choice with no value.")
        if kind == "repeat_group" and not question.get("questions"):
            say("empty_group", "is a repeat group with no questions in it.")
        elif kind != "repeat_group" and question.get("questions"):
            say("not_used", "has questions inside it, but it is not a repeat group.")
        if kind != "calculated" and question.get("calculation"):
            say("not_used", "has a calculation, but its type does not use it. Remove it.")

    def _limits(self, question: Question, say: Say) -> None:
        kind = question["type"]
        limits: dict[str, Json] = question.get("constraints") or {}
        if set(limits) - set(LIMITS.get(kind, ())):
            say("limit_unfit", "has a limit that does not fit its type. Remove it.")
            return
        if kind == "rating" and not set(RANGE) <= set(limits):
            say("rating_needs_range", "needs a lowest and a highest number.")
        for name in RANGE:
            if (value := limits.get(name)) is None:
                continue
            counts = kind in ("multiple_select", "repeat_group")
            if isinstance(value, int | float) and abs(value) > MOST:
                say("number_too_big", "has a limit that is too big for a phone.")
                return
            if not is_answer("integer" if counts else kind, value) or (
                (counts and value < 0) or (kind not in ("decimal", "date", "time") and value % 1)
            ):
                say("limit_unfit", "has a limit that can never be its answer. Change it.")
                return
        for low, high in (RANGE, LENGTH):
            least, most = limits.get(low), limits.get(high)
            if least is not None and most is not None and least > most:
                say("min_above_max", "has a lowest limit that is above the highest one.")
        if kind == "repeat_group" and max(limits.get(n) or 0 for n in RANGE) > MOST_ROWS:
            say("too_many_rows", f"can be repeated {MOST_ROWS} times at most. Lower its limit.")
        if kind == "multiple_select" and limits.get("min", 0) > len(question.get("options", ())):
            say("limit_unfit", "asks for more choices than it has.")

    def _study_number(self) -> None:
        """Always asked and in the data, because it is what tells one record from another."""
        for section in self.form["sections"]:
            for q in section["questions"]:
                if (
                    q["key"] == STUDY_NUMBER
                    and q["type"] in ("short_text", "integer")
                    and q.get("required")
                    and not (q.get("identifier") or q.get("relevance") or section.get("relevance"))
                ):
                    return
        self._of_form(
            "study_number_missing",
            "Each record needs a study number. Add a question with the short name "
            f'"{STUDY_NUMBER}". '
            "It must be a short text or a whole number, required, always asked, and not marked "
            "as identifying.",
        )

    def serves_nothing(self, question: Question) -> None:
        text = "serves no objective, question, hypothesis or variable of your study."
        self._about(question, stops=False)("serves_nothing", text)


def check(kind: str, form: Mapping[str, Json]) -> list[Finding]:
    return _Check(kind, form).run()


# What the questions are for


def _leads_to(ids: Iterable[UUID], links: Sequence[tuple[UUID, UUID]]) -> set[UUID]:
    after: dict[UUID, list[UUID]] = {}
    for one, other in links:
        after.setdefault(one, []).append(other)
    found = set(ids)
    waiting = list(found)
    while waiting:
        for one in after.get(waiting.pop(), ()):
            if one not in found:
                found.add(one)
                waiting.append(one)
    return found


def coverage(
    form: Mapping[str, Json],
    serves: Mapping[str, Sequence[UUID]],
    parts: Sequence[ComponentShown],
    links: Sequence[tuple[UUID, UUID]],
) -> tuple[list[Covered], list[Finding]]:
    """`links` are the sure ones, from a part to what it is for: a variable that measures an
    objective serves it."""
    wanted = [p for p in parts if p.kind in SERVED]
    asked: dict[UUID, list[str]] = {}
    for key, ids in serves.items():
        for id in ids:
            asked.setdefault(id, []).append(key)
    reached = _leads_to(asked, links)
    covered = [
        Covered(
            component_id=p.id,
            kind=p.kind,  # pyright: ignore[reportArgumentType]
            name=str(p.details.get("name") or p.label or p.content[:200]),
            questions=sorted(asked.get(p.id, [])),
            served=p.id in reached,
        )
        for p in wanted
    ]
    out: list[Finding] = []
    for p, c in zip(wanted, covered, strict=True):
        aim = p.kind == "objective" and p.details.get("scope") == "specific"
        if c.served or p.status != "confirmed" or not (aim or p.kind == "variable"):
            continue
        what, code = (
            ("objective", "objective_unserved") if aim else ("variable", "variable_unserved")
        )
        text = f'No question serves this {what}: "{_short(c.name.rstrip("."))}".'
        out.append(Finding(code=code, stops=False, text=text, component_id=p.id))
    known = {p.id for p in wanted}
    names = _Check("", form)
    for q in names.logic.everything.values():
        helper = q["type"] in ("consent", "repeat_group") or q.get("identifier")
        if helper or q["key"] == STUDY_NUMBER or known & set(serves.get(q["key"], ())):
            continue
        names.serves_nothing(q)
    return covered, out + names.out
