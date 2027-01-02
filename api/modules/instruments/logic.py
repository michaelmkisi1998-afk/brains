"""Whether the rules and calculations of a form can work: what they look at, and how."""

import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from modules.instruments.form_rules import MOST, NUMBERS, TEXTS, is_date, worked_out

Json = Any
Question = Mapping[str, Json]
Seen = Mapping[str, Question]
"""The questions that stand before this one, and that it can look at."""
Say = Callable[[str, str], None]
"""Takes the code and the words."""

ORDER = ("above", "at_least", "below", "at_most")
ORDERED = (*NUMBERS, "date", "time")
TIME = re.compile("([01][0-9]|2[0-3]):[0-5][0-9]")
SAME = (*ORDERED, *TEXTS, "yes_no", "consent", "single_select")


class Logic:
    def __init__(self, everything: Seen, group_of: Mapping[str, str]) -> None:
        self.everything, self.group_of = everything, group_of

    def _find(self, key: str, before: Seen, owner: str | None, say: Say) -> Question | None:
        if found := before.get(key):
            return found
        if key == owner:
            say("own_question", "looks at its own answer. Choose a question before it.")
        elif key not in self.everything:
            say("unknown_question", f'looks at "{key}", but the form has no such question.')
        elif key in self.group_of and self.group_of[key] != self.group_of.get(owner or ""):
            text = f'looks at "{key}", which is asked many times inside "{self.group_of[key]}".'
            say("inside_group", f"{text} Only a total or a count can look into a repeat group.")
        else:
            say("later_question", f'looks at "{key}", which is not before it. Move one of them.')
        return None

    # When a question is asked

    def rule(self, rule: Json, before: Seen, owner: str | None, say: Say) -> None:
        if rule is None:
            return
        for name in ("all", "any"):
            for one in rule.get(name, ()):
                self.rule(one, before, owner, say)
        if "not" in rule:
            self.rule(rule["not"], before, owner, say)
        if "question" in rule:
            self._compare(rule, before, owner, say)

    def _compare(self, rule: Json, before: Seen, owner: str | None, say: Say) -> None:
        key, how, value = rule["question"], rule["is"], rule.get("value")
        target = self._find(key, before, owner, say)
        if not target or how in ("answered", "not_answered"):
            return
        if target.get("identifier"):
            # Whether a question was asked is seen in the ordinary answers.
            text = f'depends on the answer to "{key}", which identifies a person.'
            say("identifier_used", f"{text} It can only depend on whether that was answered.")
        kind = target["type"]
        fits = {"includes": ("multiple_select",)} | dict.fromkeys(ORDER, ORDERED)
        if kind not in fits.get(how, SAME):
            say("comparison_unfit", f'compares "{key}" in a way that does not fit its answer.')
        elif isinstance(value, int | float) and abs(value) > MOST:
            say("number_too_big", "uses a number that is too big for a phone.")
        elif not is_answer(kind, value):
            say("value_unfit", f'compares "{key}" with something that is never its answer.')
        elif "select" in kind and value not in {o["value"] for o in target.get("options", ())}:
            say("unknown_option", f'looks for "{value}", which is not a choice of "{key}".')

    # What is worked out

    def sum(self, question: Question, before: Seen, say: Say) -> None:
        said: list[str] = []

        def tell(code: str, text: str) -> None:
            said.append(code)
            say(code, text)

        sum_ = question["calculation"]
        self._need("number", sum_, question, before, tell)
        if not said and _never(sum_):
            say("calculation_unfit", "divides by zero or gets too big, so it has no result.")

    def _need(self, wanted: str, sum_: Json, question: Question, before: Seen, say: Say) -> None:
        found = self._gives(sum_, question, before, say)
        if found and found != wanted:
            text = "works with a date where it needs a number, so it has no result."
            if wanted == "date":
                text = "counts years between things that are not both dates, so it has no result."
            say("calculation_unfit", text)

    def _gives(self, sum_: Json, question: Question, before: Seen, say: Say) -> str | None:
        """ "number" or "date". None if something was already said about it."""
        [(how, inside)] = sum_.items()
        if how == "number":
            if abs(inside) > MOST:
                say("number_too_big", "uses a number that is too big for a phone.")
            return "number"
        if how == "today":
            return "date"
        if how == "answer":
            return self._answer(inside, question, before, say)
        if how in ("count_of", "sum_of"):
            self._over_rows(how, inside, question, before, say)
            return "number"
        if how == "round":
            if not 0 <= inside[1] <= 6:
                say("round_places", "can be rounded to 0 to 6 decimal places.")
            inside = inside[:1]
        for one in inside:
            if how != "years_between":
                self._need("number", one, question, before, say)
            elif not ("answer" in one and self._age(one["answer"], before)):
                self._need("date", one, question, before, say)
        return "number"

    def _age(self, key: str, before: Seen) -> bool:
        """A date of birth identifies a person, but an age in whole years does not. This is the
        one way out for it."""
        return key in before and before[key]["type"] == "date"

    def _locked(self, target: Question, question: Question, say: Say) -> None:
        if target.get("identifier") and not question.get("identifier"):
            text = f'copies from "{target["key"]}", which identifies a person.'
            say("identifier_used", f"{text} Mark this one as identifying too, or leave it out.")

    def _answer(self, key: str, question: Question, before: Seen, say: Say) -> str | None:
        if not (target := self._find(key, before, question["key"], say)):
            return None
        self._locked(target, question, say)
        if target["type"] in NUMBERS:
            return "number"
        if target["type"] == "date":
            return "date"
        say("calculation_unfit", f'works with "{key}", whose answer is never a number.')
        return None

    def _over_rows(
        self, how: str, inside: Json, question: Question, before: Seen, say: Say
    ) -> None:
        name = inside if how == "count_of" else inside[0]
        if not (group := self._find(name, before, question["key"], say)):
            return
        if group["type"] != "repeat_group":
            say("not_a_group", f'counts over "{name}", which is not a repeat group.')
        elif how == "sum_of":
            child = next((q for q in group.get("questions", ()) if q["key"] == inside[1]), None)
            if not child:
                say("unknown_question", f'adds up "{inside[1]}", which is not inside "{name}".')
                return
            self._locked(child, question, say)
            if child["type"] not in NUMBERS:
                say("calculation_unfit", f'adds up "{inside[1]}", which is never a number.')


def is_answer(kind: str, value: Json) -> bool:
    if kind in ("yes_no", "consent"):
        return isinstance(value, bool)
    if kind in NUMBERS:
        return isinstance(value, int | float) and not isinstance(value, bool)
    if not isinstance(value, str):
        return False
    if kind == "time":
        return bool(TIME.fullmatch(value))
    return kind != "date" or is_date(value)


def _parts(sum_: Json) -> Sequence[Json]:
    [(how, inside)] = sum_.items()
    if how in ("number", "today", "answer", "count_of", "sum_of"):
        return ()
    return inside[:1] if how == "round" else inside


def _fixed(sum_: Json) -> bool:
    return "number" in sum_ or (bool(_parts(sum_)) and all(map(_fixed, _parts(sum_))))


def _never(sum_: Json) -> bool:
    """No answers can give this a result."""
    if any(map(_never, _parts(sum_))):
        return True
    if any(_fixed(one) and not worked_out(one, {}, "") for one in sum_.get("divide", ())[1:]):
        return True
    return _fixed(sum_) and worked_out(sum_, {}, "") is None
