"""What is kept of a record, and where. Every expected value was worked out by hand."""

import json
from hashlib import sha256
from typing import Any
from uuid import UUID

import pytest

from modules.fieldwork.rules import Damaged, Kept, read, sort_out
from modules.instruments.service import FieldForm, Published

Json = dict[str, Any]
ID, FORM = (UUID(int=n) for n in (1, 2))
PHOTO, VOICE = "ab" * 32, "cd" * 32


def ask(key: str, type: str, **other: Any) -> Json:
    return {"key": key, "type": type, "label": {"en": key}} | other


QUESTIONS: list[Json] = [
    ask("village", "short_text"),
    ask("name", "short_text", identifier=True),
    ask("wet", "yes_no"),
    ask("why_dry", "short_text", relevance={"question": "wet", "is": "equals", "value": False}),
    ask("picture", "image"),
    ask(
        "people",
        "repeat_group",
        questions=[
            ask("called", "short_text", identifier=True),
            ask("age", "integer"),
            ask("voice", "audio", identifier=True),
        ],
    ),
    ask("day", "date", constraints={"not_future": True}),
    ask("total", "calculated", calculation={"count_of": "people"}),
]
KEYS = [*(q["key"] for q in QUESTIONS), "called", "age", "voice", "study_number"]
IDS = {key: UUID(int=100 + n) for n, key in enumerate(KEYS)}


def form(*questions: Json, kind: str = "questionnaire", consent: bool = False) -> FieldForm:
    head = {"requires_consent": True} if consent else {}
    definition: Json = head | {
        "sections": [{"title": {}, "questions": list(questions or QUESTIONS)}]
    }
    version = Published(FORM, UUID(int=3), 1, "Wells", kind, "", open=True)
    return FieldForm(version, definition, IDS)


def text(answers: Any, **other: Any) -> str:
    base = {"id": str(ID), "form": str(FORM), "consent": None, "answers": answers}
    base["completed_at"] = "2026-12-30T01:30:00+03:00"
    return json.dumps(base | other)


def digest(sent: str) -> str:
    return sha256(sent.encode()).hexdigest()


def keep(answers: Any, to: FieldForm | None = None, **other: Any) -> Kept:
    sent = text(answers, **other)
    return sort_out(to or form(), read(sent, digest(sent)))


def test_a_clean_record_needs_no_second_copy() -> None:
    kept = keep({"village": "Bahi", "wet": True, "total": 0})
    # Nobody was listed, so the total is 0.
    assert kept.answers == {"village": "Bahi", "wet": True, "total": 0}
    assert (kept.faults, kept.whole_text, kept.identifiers, kept.media) == ([], False, {}, set())


def test_names_go_apart_also_from_the_rows_of_a_group() -> None:
    people = [{"called": "Asha", "age": 30}, {"age": 4}, {"called": "Juma", "voice": VOICE}]
    kept = keep({"name": "Neema", "people": people, "picture": PHOTO})
    assert kept.answers == {
        "people": [{"age": 30}, {"age": 4}, {}],
        "picture": PHOTO,
        "total": 3,
    }
    assert kept.identifiers == {
        IDS["name"]: "Neema",
        IDS["called"]: [[0, "Asha"], [2, "Juma"]],
        IDS["voice"]: [[2, VOICE]],
    }
    assert kept.media == {(IDS["picture"], PHOTO), (IDS["voice"], VOICE)}
    assert not kept.whole_text


@pytest.mark.parametrize(
    "people", [{"called": "Asha"}, "Asha", [{"called": "Asha"}, "Juma"], [["Asha"]]]
)
def test_a_group_of_the_wrong_shape_never_shows_a_name(people: Any) -> None:
    kept = keep({"people": people})
    assert "Asha" not in json.dumps([kept.answers, kept.faults])
    assert "Juma" not in json.dumps([kept.answers, kept.faults])
    assert kept.whole_text, "So that nothing is lost"
    assert {"key": "people", "what": "type"}.items() <= kept.faults[0].items()


def test_a_wrong_answer_is_kept_and_marked() -> None:
    kept = keep({"wet": "yes", "day": "2027-01-01"})
    assert kept.answers == {"wet": "yes", "day": "2027-01-01", "total": 0}
    assert kept.faults == [{"key": "wet", "what": "type"}, {"key": "day", "what": "future"}]
    assert not kept.whole_text


def test_the_day_is_the_one_where_the_record_was_made() -> None:
    """01:30 in Dodoma on the 30th is still the 29th in UTC."""
    assert keep({"day": "2026-12-30"}).faults == []
    later = keep({"day": "2026-12-30"}, completed_at="2026-12-29T22:30:00+00:00")
    assert later.faults == [{"key": "day", "what": "future"}]


def test_an_unknown_question_is_marked_without_its_name() -> None:
    kept = keep({"village": "Bahi", "Asha Juma": 1, "other": 2})
    assert kept.answers == {"village": "Bahi", "total": 0}
    assert (kept.faults, kept.whole_text) == ([{"key": "", "what": "unknown"}], True)


@pytest.mark.parametrize("letter", ["\x00", "\ud800"])
def test_a_letter_that_cannot_be_saved(letter: str) -> None:
    kept = keep({"village": f"Ba{letter}hi", "people": [{f"ag{letter}e": 3}], f"wet{letter}": True})
    assert kept.answers == {"village": "Bahi", "people": [{}], "total": 1}
    faults = [{"key": k, "what": "letter"} for k in ("village", "people")]
    assert kept.faults == [*faults, {"key": "", "what": "unknown"}]
    assert kept.whole_text


@pytest.mark.parametrize(
    ("answers", "kept"),
    [
        ({"wet": True, "why_dry": "broken pump"}, {"wet": True, "total": 0}),
        ({"total": 9}, {"total": 0}),
    ],
    ids=["not asked", "worked out differently"],
)
def test_what_is_left_out_is_marked_and_still_there(answers: Json, kept: Json) -> None:
    found = keep(answers)
    assert found.answers == kept
    assert (found.faults, found.whole_text) == ([{"key": "", "what": "left_out"}], True)


def test_what_was_left_empty_is_not_a_loss() -> None:
    kept = keep({"village": "  ", "name": None, "people": [], "why_dry": ""})
    assert (kept.answers, kept.faults, kept.whole_text) == ({"total": 0}, [], False)


def test_true_is_not_one() -> None:
    kept = keep({"people": [{"age": True}]})
    assert kept.answers["people"] == [{"age": True}]
    assert kept.faults == [{"key": "age", "what": "type", "row": 0}]


@pytest.mark.parametrize("asks", [True, False])
def test_a_refusal_keeps_nothing_that_was_said(asks: bool) -> None:
    answers = {"village": "Bahi", "name": "Neema", "picture": PHOTO, "odd": "Neema"}
    kept = keep(answers, form(consent=asks), consent=False, more="Neema")
    assert kept == Kept(consent=False)


def test_without_a_word_about_consent_nothing_is_kept_but_it_is_marked() -> None:
    kept = keep({"village": "Bahi"}, form(consent=True))
    assert kept == Kept(faults=[{"key": "", "what": "consent"}])


def test_a_yes_keeps_the_answers() -> None:
    kept = keep({"village": "Bahi"}, form(consent=True), consent=True)
    assert (kept.answers, kept.consent) == ({"village": "Bahi", "total": 0}, True)


@pytest.mark.parametrize(
    ("answer", "number"),
    [(" P-007 ", "P-007"), (12, "12"), (12.0, "12"), (True, None), ("", None), ("x" * 201, None)],
)
def test_the_study_number_of_a_patient_file(answer: Any, number: str | None) -> None:
    question = ask("study_number", "short_text" if isinstance(answer, str) else "integer")
    file = form(question, kind="record_extraction")
    assert keep({"study_number": answer}, file).record_number == number
    assert (
        keep({"study_number": answer}, form(ask("study_number", "short_text"))).record_number
        is None
    )


@pytest.mark.parametrize(
    "sent",
    [
        "",
        "words",
        "[]",
        "{}",
        '{"id": 1, "form": 2}',
        text({"day": float("nan")}),
        '{"id": "' + str(ID) + '"}',
        '{"answers": ' + "[" * 100_000,
        '{"answers": ' + "9" * 5_000 + "}",
        text({}).replace("null", '"\x00"'),
    ],
)
def test_a_damaged_text(sent: str) -> None:
    with pytest.raises(Damaged):
        read(sent, digest(sent))


def test_a_text_that_is_not_what_was_stored() -> None:
    with pytest.raises(Damaged):
        read(text({}), digest(text({"village": "Bahi"})))
    with pytest.raises(Damaged):
        read("\ud800", "0" * 64)


@pytest.mark.parametrize(
    "other",
    [
        {"completed_at": "yesterday"},
        {"completed_at": "2026-12-30T01:30:00"},
        {"completed_at": "1970-01-01T00:00:00Z"},
        {"completed_at": 5},
    ],
)
def test_a_time_that_cannot_be_right_is_marked(other: Json) -> None:
    kept = keep({"village": "Bahi"}, **other)
    assert (kept.faults, kept.whole_text) == ([{"key": "", "what": "time"}], True)


@pytest.mark.parametrize("other", [{"battery": 5}, {"app_version": 3}, {"consent": "yes"}])
def test_more_than_a_record_has_places_for(other: Json) -> None:
    assert keep({"village": "Bahi"}, **other).whole_text


def test_a_name_that_is_there_twice_keeps_the_whole_text() -> None:
    sent = text({}).replace("{}", '{"village": "Bahi", "village": "Chamwino"}')
    assert sort_out(form(), read(sent, digest(sent))).whole_text


def test_answers_that_are_no_list_of_answers() -> None:
    kept = keep(["Bahi"])
    assert (kept.faults, kept.whole_text) == ([{"key": "", "what": "type"}], True)


def test_too_deep_or_too_big_for_the_database() -> None:
    deep: Any = "Bahi"
    for _ in range(20):
        deep = [deep]
    kept = keep({"village": deep})
    assert "Bahi" not in json.dumps(kept.answers)
    assert kept.whole_text
    huge = text({"village": 0}).replace("0}", "1e999}")
    assert sort_out(form(), read(huge, digest(huge))).whole_text


def test_too_much_for_one_record_is_kept_as_its_text_only() -> None:
    rows = [{"age": 5}] * 201
    kept = keep({"village": "Bahi", "people": rows})
    assert (kept.answers, kept.faults) == ({}, [{"key": "", "what": "too_big"}])
    assert kept.whole_text
    assert not keep({"people": rows[1:]}).whole_text, "200 rows fit"


def test_only_the_first_faults_are_written_down() -> None:
    groups = [ask(f"g{n}", "repeat_group", questions=[ask(f"a{n}", "integer")]) for n in range(2)]
    ids = {k: UUID(int=300 + n) for n, k in enumerate(("g0", "a0", "g1", "a1", "study_number"))}
    to = form(*groups)
    to = FieldForm(to.version, to.definition, ids)
    kept = keep({f"g{n}": [{f"a{n}": "x"}] * 200 for n in range(2)}, to)
    assert len(kept.faults) == 201
    assert kept.faults[-1] == {"key": "", "what": "more"}
