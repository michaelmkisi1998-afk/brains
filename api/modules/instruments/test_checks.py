"""What stops a form, and what is only advice. No database."""

from typing import Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from modules.instruments.checks import CANNOT_BE_SAVED, check, coverage
from modules.instruments.definition import FormDefinition
from modules.instruments.form_rules import look
from modules.instruments.starters import STARTERS, starter
from modules.research.schemas import ComponentShown

Json = dict[str, Any]
BIG = 2**53  # One more than a phone can count.


def ask(key: str, type: str = "integer", **more: Any) -> Json:
    if type.endswith("_select"):
        more = {"options": [option("f"), option("m")]} | more
    if type == "rating":
        more = {"constraints": {"min": 1, "max": 5}} | more
    return {"key": key, "type": type, "label": {"en": f"Wells {key}"}, **more}


def option(value: str, label: str = "Word") -> Json:
    return {"value": value, "label": {"en": label}}


def when(key: str, how: str, *value: Any) -> Json:
    return {"question": key, "is": how} | ({"value": value[0]} if value else {})


def rows(*inside: Json, key: str = "kids") -> Json:
    return ask(key, "repeat_group", questions=list(inside))


def worked(sum_: Json, key: str = "total", **more: Any) -> Json:
    return ask(key, "calculated", calculation=sum_, **more)


def form(*questions: Json, **more: Any) -> Json:
    return {"sections": [{"title": {"en": "One"}, "questions": list(questions)}], **more}


def codes(raw: Json, kind: str = "questionnaire", *, stops: bool = True) -> list[str]:
    definition = FormDefinition.model_validate(raw).as_json()
    return [f.code for f in check(kind, definition) if f.stops is stops]


AGE, BORN = ask("age"), ask("born", "date")
SEX, SICK = ask("sex", "single_select"), ask("sick", "multiple_select")
FINE: list[Json] = [
    form(AGE, ask("b", relevance=when("age", "above", 5))),
    form(AGE, ask("b", relevance=when("age", "at_most", 5.5))),
    form(BORN, ask("b", relevance=when("born", "below", "2020-02-29"))),
    form(ask("t", "time"), ask("b", relevance=when("t", "at_least", "08:00"))),
    form(SEX, ask("b", relevance=when("sex", "not_equals", "m"))),
    form(SICK, ask("b", relevance=when("sick", "includes", "f"))),
    form(ask("y", "yes_no"), ask("b", relevance=when("y", "equals", False))),
    form(ask("w", "short_text"), ask("b", relevance={"not": when("w", "equals", "Maji")})),
    form(rows(ask("a")), ask("b", relevance=when("kids", "not_answered"))),
    form(AGE, rows(ask("a", relevance=when("age", "above", 5)), ask("c"))),
    form(rows(ask("a"), ask("c", relevance=when("a", "equals", 1)))),
    form(rows(ask("a")), worked({"sum_of": ["kids", "a"]})),
    form(rows(ask("a")), worked({"count_of": "kids"})),
    form(rows(ask("a")) | {"constraints": {"max": 200}}),
    form(BORN, worked({"years_between": [{"answer": "born"}, {"today": True}]})),
    form(AGE, worked({"divide": [{"answer": "age"}, {"number": 2}]})),
    form(AGE, worked({"divide": [{"number": 2}, {"answer": "age"}]})),
    form(AGE, worked({"round": [{"answer": "age"}, 6]}), worked({"answer": "total"}, "two")),
    form(ask("n", constraints={"min": 2**53 - 1})),
    form(ask("n", "decimal", constraints={"min": 0.5, "max": 0.5})),
    form(ask("n", "multiple_select", constraints={"min": 2, "max": 2})),
    form(
        ask("p", "location"), gps_enabled=True, requires_consent=True, consent_text={"en": "Yes?"}
    ),
]
WRONG: list[tuple[str, Json]] = [
    ("empty_form", {"sections": []}),
    ("empty_section", form()),
    ("empty_group", form(rows())),
    ("title_missing", {"sections": [{"questions": [AGE]}]}),
    ("label_missing", form({"key": "a", "type": "integer", "label": {"en": " \u00a0"}})),
    ("option_label_missing", form(ask("a", "single_select", options=[option("f", "")]))),
    ("option_missing", form(ask("a", "single_select", options=[option(" ")]))),
    ("no_options", form(ask("a", "multiple_select", options=[]))),
    ("duplicate_option", form(ask("a", "single_select", options=[option("f"), option("f")]))),
    ("bad_key", form(ask("Age"))),
    ("bad_key", form(ask("a" * 33))),
    ("bad_key", form(ask("age\n"))),
    ("nested_group", form(rows(rows(ask("a"), key="more")))),
    ("not_used", form(ask("a", options=[option("f")]))),
    ("not_used", form(ask("a", questions=[AGE]))),
    ("not_used", form(ask("a", calculation={"number": 1}))),
    # What a rule looks at
    ("unknown_question", form(ask("a", relevance=when("nobody", "answered")))),
    ("own_question", form(ask("a", relevance=when("a", "answered")))),
    ("later_question", form(ask("a", relevance=when("b", "answered")), ask("b"))),
    ("later_question", form(rows(ask("a", relevance=when("kids", "answered"))))),
    ("later_question", form(rows(ask("a", relevance=when("b", "answered")), ask("b")))),
    ("inside_group", form(rows(ask("a")), ask("b", relevance=when("a", "answered")))),
    (
        "inside_group",
        form(rows(ask("a")), rows(ask("b", relevance=when("a", "answered")), key="c")),
    ),
    ("inside_group", form(rows(ask("a")), worked({"answer": "a"}))),
    # How it compares
    ("comparison_unfit", form(SEX, ask("b", relevance=when("sex", "above", "f")))),
    ("comparison_unfit", form(ask("w", "long_text"), ask("b", relevance=when("w", "below", "x")))),
    ("comparison_unfit", form(SEX, ask("b", relevance=when("sex", "includes", "f")))),
    ("comparison_unfit", form(SICK, ask("b", relevance=when("sick", "equals", "f")))),
    ("comparison_unfit", form(ask("i", "image"), ask("b", relevance=when("i", "equals", "f")))),
    ("value_unfit", form(AGE, ask("b", relevance=when("age", "equals", True)))),
    ("value_unfit", form(AGE, ask("b", relevance=when("age", "above")))),
    ("value_unfit", form(ask("y", "yes_no"), ask("b", relevance=when("y", "equals", 1)))),
    ("value_unfit", form(BORN, ask("b", relevance=when("born", "above", "2026-02-29")))),
    ("value_unfit", form(ask("t", "time"), ask("b", relevance=when("t", "above", "24:00")))),
    ("unknown_option", form(SEX, ask("b", relevance=when("sex", "equals", "x")))),
    ("unknown_option", form(SICK, ask("b", relevance=when("sick", "includes", "x")))),
    ("number_too_big", form(AGE, ask("b", relevance=when("age", "below", BIG)))),
    ("number_too_big", form(ask("a", constraints={"max": BIG}))),
    ("number_too_big", form(worked({"number": -BIG}))),
    # What is worked out
    ("calculation_missing", form(ask("a", "calculated"))),
    ("calculation_unfit", form(worked({"today": True}))),
    ("calculation_unfit", form(SEX, worked({"answer": "sex"}))),
    ("calculation_unfit", form(BORN, worked({"add": [{"answer": "born"}, {"number": 1}]}))),
    (
        "calculation_unfit",
        form(AGE, worked({"years_between": [{"answer": "age"}, {"today": True}]})),
    ),
    ("calculation_unfit", form(AGE, worked({"divide": [{"answer": "age"}, {"number": 0}]}))),
    (
        "calculation_unfit",
        form(
            AGE,
            worked(
                {
                    "divide": [
                        {"answer": "age"},
                        {"subtract": [{"number": 2}, {"number": 2}]},
                    ]
                }
            ),
        ),
    ),
    ("calculation_unfit", form(worked({"add": [{"number": BIG - 1}, {"number": BIG - 1}]}))),
    ("calculation_unfit", form(rows(ask("w", "short_text")), worked({"sum_of": ["kids", "w"]}))),
    ("not_a_group", form(AGE, worked({"count_of": "age"}))),
    ("unknown_question", form(rows(ask("a")), AGE, worked({"sum_of": ["kids", "age"]}))),
    ("round_places", form(AGE, worked({"round": [{"answer": "age"}, 7]}))),
    ("round_places", form(AGE, worked({"round": [{"answer": "age"}, -1]}))),
    # Limits
    ("min_above_max", form(ask("a", constraints={"min": 5, "max": 4}))),
    ("min_above_max", form(ask("a", "short_text", constraints={"min_length": 5, "max_length": 4}))),
    ("min_above_max", form(ask("a", "time", constraints={"min": "10:00", "max": "09:00"}))),
    ("too_many_rows", form(rows(ask("a")) | {"constraints": {"max": 201}})),
    ("too_many_rows", form(rows(ask("a")) | {"constraints": {"min": 201}})),
    ("rating_needs_range", form(ask("a", "rating", constraints={"min": 1}))),
    ("limit_unfit", form(ask("a", constraints={"min_length": 5}))),
    ("limit_unfit", form(ask("a", "yes_no", constraints={"min": 0}))),
    ("limit_unfit", form(ask("a", "date", constraints={"min": 5}))),
    ("limit_unfit", form(ask("a", constraints={"min": "2020-01-01"}))),
    ("limit_unfit", form(ask("a", "multiple_select", constraints={"min": 3}))),
    ("limit_unfit", form(ask("a", "multiple_select", constraints={"min": -1}))),
    # Consent, places and people
    ("consent_missing", form(AGE, requires_consent=True)),
    ("gps_off", form(ask("a", "location"))),
    ("identifier_unfit", form(rows(ask("a")) | {"identifier": True})),
]


@pytest.mark.parametrize("raw", FINE)
def test_a_form_that_can_work_has_no_problems(raw: Json) -> None:
    assert codes(raw) == []
    definition = FormDefinition.model_validate(raw).as_json()
    keys = [q["key"] for q in definition["sections"][0]["questions"]]
    for answer in (None, 7, -0.5, "f", "2020-02-29", True, ["f"], [{"a": 1}], {"lat": 1}):
        look(definition, dict.fromkeys(keys, answer), True, "2026-12-30")  # It never crashes.


@pytest.mark.parametrize(("code", "raw"), WRONG, ids=[f"{n}-{w[0]}" for n, w in enumerate(WRONG)])
def test_each_problem_is_found_once_and_alone(code: str, raw: Json) -> None:
    assert codes(raw) == [code]


def test_the_same_key_twice_is_said_of_both() -> None:
    assert codes(form(ask("a"), rows(ask("a")))) == ["duplicate_key"] * 2
    assert {"bad_key", "duplicate_key", "duplicate_option"} == set(CANNOT_BE_SAVED)


def test_a_section_looks_only_at_the_sections_before_it() -> None:
    sections = [
        {"title": {"en": "One"}, "questions": [AGE]},
        {"title": {"en": "Two"}, "questions": [SEX], "relevance": when("age", "above", 5)},
    ]
    assert codes({"sections": sections}) == []
    sections[1]["relevance"] = when("sex", "equals", "f")
    [found] = check(
        "questionnaire", FormDefinition.model_validate({"sections": sections}).as_json()
    )
    assert (found.code, found.section, found.key) == ("later_question", 2, None)


def test_words_are_needed_in_every_language() -> None:
    raw = form(ask("a", "single_select", hint={"en": "Ask gently"}), languages=["en", "sw"])
    assert codes(raw) == ["title_missing", "label_missing", "option_label_missing"]
    assert codes(raw, stops=False) == ["hint_missing"]


def test_a_problem_names_the_question_in_plain_words() -> None:
    raw = FormDefinition.model_validate(form(ask("a", relevance=when("b", "answered")))).as_json()
    [found] = check("questionnaire", raw)
    assert found.key == "a"
    assert found.text == 'Question "Wells a" (a) looks at "b", but the form has no such question.'


# Who a person is


def test_an_identifying_answer_never_reaches_the_ordinary_ones() -> None:
    who = ask("who", "short_text", identifier=True)
    born = ask("born", "date", identifier=True)
    money = ask("money", identifier=True)
    leaks = [
        form(who, ask("b", relevance=when("who", "equals", "Asha"))),
        form(who, ask("b", relevance=when("who", "equals", "Asha"), identifier=True)),
        form(money, worked({"answer": "money"})),
        form(rows(money), worked({"sum_of": ["kids", "money"]})),
    ]
    for raw in leaks:
        assert codes(raw) == ["identifier_used"]
    safe = [
        form(who, ask("b", relevance=when("who", "not_answered"))),
        form(money, worked({"answer": "money"}, identifier=True)),
        form(born, worked({"years_between": [{"answer": "born"}, {"today": True}]})),
    ]
    for raw in safe:
        assert codes(raw) == []


@pytest.mark.parametrize(
    ("label", "seems"),
    [
        *(("What is your name?", True), ("Phone number", True), ("Jina lako nani?", True)),
        *(("Your ID number", True), ("Home address", True), ("Namba ya simu", True)),
        *(("How deep is the well?", False), ("Did it rain?", False)),
    ],
)
def test_a_question_about_who_someone_is_gets_advice(label: str, seems: bool) -> None:
    one = ask("a", "short_text") | {"label": {"en": label}}
    assert codes(form(one)) == []
    assert codes(form(one), stops=False) == ["looks_identifying"] * seems
    assert codes(form(one | {"identifier": True}), stops=False) == []


@pytest.mark.parametrize("type", ["image", "audio", "file"])
def test_a_photo_or_voice_gets_advice(type: str) -> None:
    photo = ask("a", type)
    assert codes(form(photo)) == []
    assert codes(form(photo), stops=False) == ["may_identify"]
    assert codes(form(photo | {"identifier": True}), stops=False) == []


def test_a_place_without_consent_gets_advice() -> None:
    assert codes(form(AGE, gps_enabled=True), stops=False) == ["gps_without_consent"]


def test_every_record_needs_a_study_number() -> None:
    number = ask("study_number", "short_text", required=True)
    assert codes(form(number), "record_extraction") == []
    for other in (
        AGE,
        number | {"required": False},
        number | {"identifier": True},
        number | {"type": "long_text"},
        rows(number),
    ):
        assert codes(form(other), "record_extraction") == ["study_number_missing"]
    assert codes(
        form(AGE, number | {"relevance": when("age", "above", 5)}), "record_extraction"
    ) == ["study_number_missing"]


# What the questions are for

AIM, OTHER, WHY, DEPTH, GUESS = (UUID(int=n) for n in range(1, 6))


def part(id: UUID, kind: str, status: str = "confirmed", **details: Any) -> ComponentShown:
    empty = dict.fromkeys(("label", "source_section_id", "source_page", "source_excerpt"))
    row = {"id": id, "kind": kind, "content": f"Part {id.int}", "position": 1, "version": 1}
    return ComponentShown.model_validate(empty | row | {"status": status, "details": details})


def test_what_no_question_serves_is_named() -> None:
    parts = [
        part(AIM, "objective", scope="specific"),
        part(OTHER, "objective", scope="specific"),
        part(WHY, "question"),
        part(DEPTH, "variable", name="depth"),
        part(GUESS, "variable", "suggested", name="guess"),
    ]
    raw = form(AGE, BORN, ask("who", "short_text", identifier=True), rows(ask("a")))
    definition = FormDefinition.model_validate(raw).as_json()
    # A question of the form serves a research question, and that one answers the first objective.
    covered, advice = coverage(definition, {"age": [WHY]}, parts, [(WHY, AIM)])
    assert {c.component_id: (c.questions, c.served) for c in covered} == {
        AIM: ([], True),
        OTHER: ([], False),
        WHY: (["age"], True),
        DEPTH: ([], False),
        GUESS: ([], False),
    }
    assert [(a.code, a.component_id, a.key) for a in advice] == [
        ("objective_unserved", OTHER, None),
        ("variable_unserved", DEPTH, None),
        ("serves_nothing", None, "born"),
        ("serves_nothing", None, "a"),
    ]
    assert not any(a.stops for a in advice)


# The starters


@pytest.mark.parametrize("kind", STARTERS)
def test_a_starter_needs_only_the_consent_text(kind: Any) -> None:
    raw = starter(kind).as_json()
    need = kind not in ("observation_checklist", "record_extraction")
    assert codes(raw, kind) == ["consent_missing"] * need
    assert codes(raw, kind, stops=False) == []
    look(raw, {}, True, "2026-12-30")


# What is too big or impossible is refused before it is saved


def deep(steps: int) -> Json:
    """A comparison is one step, and each "not" around it is one more."""
    rule = when("a", "answered")
    for _ in range(steps - 1):
        rule = {"not": rule}
    return form(ask("a", relevance=rule))


def groups(levels: int) -> Json:
    one = ask("a")
    for _ in range(levels):
        one = rows(one)
    return form(one)


def test_sizes_are_bounded() -> None:
    many = [option(str(n)) for n in range(301)]
    fine: list[Json] = [
        form(*[ask(f"q{n}") for n in range(500)]),
        form(ask("a", "single_select", options=many[:300])),
        {"sections": [{}] * 60},
        deep(6),
    ]
    for raw in fine:
        FormDefinition.model_validate(raw)
    bad: list[Json] = [
        form(*[ask(f"q{n}") for n in range(501)]),
        form(*[ask(f"q{n}") for n in range(400)], rows(*[ask(f"r{n}") for n in range(101)])),
        form(ask("a", "single_select", options=many)),
        form(*[ask(f"q{n}", "single_select", options=many[:300]) for n in range(17)]),
        {"sections": [{}] * 61},
        deep(7),
        groups(3),
        groups(400),
        form(languages=["en", "en"]),
        form(languages=[]),
        form(ask("a", constraints={"min": float("nan")})),
        form(ask("a", constraints={"min": float("inf")})),
        form(ask("a", constraints={"min": True})),
        form(ask("a", calculation={"add": []})),
        form(ask("a", calculation={"years_between": [{"today": True}]})),
        form(ask("a", calculation={"add": [{"number": 1}], "subtract": [{"number": 1}]})),
        form(ask("a", relevance={"maybe": 1})),
        form(ask("a", colour="red")),
    ]
    for raw in bad:
        with pytest.raises(ValidationError):
            FormDefinition.model_validate(raw)


def test_a_whole_number_is_saved_as_a_phone_writes_it() -> None:
    raw = form(ask("a", "decimal", constraints={"min": 5.0, "max": 5.5}))
    limits = FormDefinition.model_validate(raw).as_json()["sections"][0]["questions"][0]
    assert repr(limits["constraints"]) == "{'min': 5, 'max': 5.5}"


def test_a_form_that_would_take_a_phone_too_long_is_refused() -> None:
    """Each row works out each part again, so a tiny record could cost seconds."""

    def sums(parts: int, n: int = 1) -> Json:
        long = {"add": [{"add": [{"answer": "a"}] * 20}] * (parts // 20)}
        return rows(ask("a"), *(worked(long, f"t{i}") for i in range(n)))

    assert codes(form(sums(40, 8))) == []
    assert codes(form(sums(200, 20))) == ["too_much_work"]
    over = [worked({"sum_of": ["kids", "a"]}, f"s{i}") for i in range(20)]
    assert codes(form(rows(ask("a")), *over)) == [], "Once for the record"
    assert codes(form(rows(ask("a")), rows(*over, key="more"))) == ["too_much_work"]
