"""Field records as files: what stands in them, who may have them, and jobs that stop halfway.

The expected tables are worked out by hand from the forms and answers below.
"""

import csv
import json
from io import BytesIO, StringIO
from typing import Any
from uuid import UUID, uuid4
from zipfile import ZipFile

import httpx2 as httpx
import openpyxl  # pyright: ignore[reportMissingModuleSource, reportMissingTypeStubs]
import pytest
from sqlalchemy import create_engine, text

from conftest import Boss, Researcher
from core import jobs, large_files, store
from core.database import engine, transaction
from core.settings import settings
from core.test_separation import act
from modules.exports import records, service
from modules.fieldwork import reading
from modules.fieldwork.field_for_tests import Camp, Handset, ask, sha
from modules.fieldwork.field_for_tests import camp as camp
from modules.fieldwork.field_for_tests import tries as tries
from modules.instruments.schemas import FormKind
from modules.instruments.starters import starter

pytestmark = [pytest.mark.database, pytest.mark.usefixtures("bucket", "no_limit")]
Json = dict[str, Any]
A, B, C = (sha(x) for x in (b"photo", b"voice", b"paper"))


def words(en: str, sw: str) -> Json:
    return {"en": en, "sw": sw}


def options(**both: tuple[str, str]) -> list[Json]:
    return [{"value": v, "label": words(*pair)} for v, pair in both.items()]


def farm(version: int) -> Json:
    """Every type of question. The second version puts the cows first, adds beans and the soil,
    calls the well a deep one, and does not ask `old` any more."""
    deep = ("Deep well", "Kisima kirefu") if version == 2 else ("Well", "Kisima")
    crops = {"maize": ("Maize", "Mahindi"), "rice": ("Rice", "Mchele")}
    crops |= {"beans": ("Beans", "Maharage")} if version == 2 else {}
    farm, cows = ask("farm", "short_text"), ask("cows", "integer")
    questions = [
        *((cows, farm) if version == 2 else (farm, cows)),
        ask("notes", "long_text"),
        ask("owner_name", "short_text", identifier=True),
        ask("yield", "decimal", constraints={"min": 0}),
        ask("seen", "date"),
        ask("hour", "time"),
        ask("water", "single_select", options=options(well=deep, river=("River", "Mto"))),
        ask("crops", "multiple_select", options=options(**crops)),
        ask("paid", "yes_no"),
        ask("score", "rating", constraints={"min": 1, "max": 5}),
        ask("place", "location"),
        ask("photo", "image"),
        ask("voice", "audio"),
        ask("paper", "file"),
        ask("agreed", "consent"),
        ask("double", "calculated", calculation={"add": [{"answer": "cows"}, {"answer": "cows"}]}),
        ask(
            "children",
            "repeat_group",
            relevance={"question": "cows", "is": "answered"},
            questions=[ask("child_name", "short_text", identifier=True), ask("age", "integer")],
        ),
        ask("soil", "short_text") if version == 2 else ask("old", "short_text"),
    ]
    inside = [child for one in questions for child in one.get("questions", ())]
    for q in questions + inside:
        q["label"] = words(f"The {q['key']}", f"Hii {q['key']}")
    return {
        "languages": ["en", "sw"],
        "requires_consent": True,
        "gps_enabled": True,
        "consent_text": words("May I?", "Naweza?"),
        "sections": [{"title": words("Farm", "Shamba"), "questions": questions}],
    }


ALL: Json = {
    **{"farm": "=1+1", "cows": -3, "notes": "-5", "owner_name": "Neema Mfano", "yield": 2.5},
    **{"seen": "2026-12-01", "hour": "07:30", "water": "well", "crops": ["maize"], "paid": True},
    **{"score": 4, "place": {"lat": -6.17, "lon": 35.74, "within": 12}, "photo": A, "voice": B},
    **{"paper": C, "agreed": True, "old": "007"},
    "children": [{"child_name": "+Asha", "age": 3}, {"age": 5}],
}
META = [
    *("_id", "_copy_of", "_version", "_operator", "_state", "_started_at", "_completed_at"),
    *("_received_at", "_study_number", "_consent", "_late", "_incomplete", "_faults", "_misfits"),
]
COLUMNS = [
    *("cows", "farm", "notes", "yield", "seen", "hour", "water"),
    *("crops/maize", "crops/rice", "crops/beans", "paid", "score"),
    *("place/lat", "place/lon", "place/within", "photo", "voice", "paper", "agreed", "double"),
    *("soil", "old"),
]
TIMES = ["2026-12-30T08:00:00+03:00", "2026-12-30T08:20:00+03:00"]


@pytest.fixture
def no_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "count", lambda *_: 1)  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]


class Farms:
    """Two operators, two versions, and six records: full, short, refused, wrong, and two copies."""

    def __init__(self, camp: Camp) -> None:
        self.camp = camp
        camp.publish("Farm", farm(1))
        self.form = camp.titles["Farm"]
        juma, asha = camp.operator("Juma", "Farm"), camp.operator("Asha", "Farm")
        phones = [camp.phone(id) for id in (juma, asha)]
        camp.publish("Farm", farm(2))
        for id in (juma, asha):
            camp.give(id, "Farm", 2)
        self.juma, self.asha = (self._both(p) for p in phones)
        self.full = self.juma.record(ALL, "1", consent=True)
        self.short = self.asha.record({"crops": ["beans"], "water": "well"}, "2", consent=True)
        self.refused = self.asha.record({}, "2", consent=False)
        wrong = {"cows": "many", "crops": ["sorghum"]}
        self.wrong = self.juma.record(wrong, "2", consent=True)
        self.first = self.asha.record({"farm": "One"}, "2", consent=True)
        self.second = self.asha.record({"farm": "Two"}, "2", consent=True, id=self.first["id"])
        # One by one, so that they arrive in this order.
        self.juma.send(self.full)
        self.asha.send(self.short)
        self.asha.send(self.refused)
        self.juma.send(self.wrong)
        self.asha.send(self.first)
        self.asha.send(self.second)

    def _both(self, phone: Handset) -> Handset:
        found = phone.me().json()["forms"]
        return Handset(phone.client, {str(f["number"]): f["id"] for f in found})

    def ask(self, **other: Any) -> Json:
        body = {"form": self.form, "format": "csv"} | other
        made = self.camp.client.post(f"{self.camp.at}/record-exports", json=body)
        assert made.status_code == 202, made.text
        return made.json()

    def show(self, id: str) -> Json:
        return self.camp.get(f"record-exports/{id}")

    def get(self, id: str) -> bytes:
        link = self.camp.get(f"record-exports/{id}/download")["url"]
        got = httpx.get(link)
        assert got.status_code == 200
        return got.content

    def file(self, **other: Any) -> bytes:
        made = self.ask(**other)
        assert made["status"] == "preparing"
        self.camp.post.deliver()
        done = self.show(made["id"])
        assert done["status"] == "ready", done
        return self.get(made["id"])

    def received(self, id: str) -> str:
        [(at,)] = self.camp.run("SELECT created_at FROM submissions WHERE id = :i", i=id)
        return at.astimezone(reading.STUDY_TIME).isoformat(timespec="seconds")


@pytest.fixture
def farms(camp: Camp) -> Farms:
    return Farms(camp)


def tables(data: bytes) -> dict[str, list[list[str]]]:
    with ZipFile(BytesIO(data)) as z:
        read = {n: z.read(n).decode("utf-8-sig") for n in z.namelist()}
    return {
        name.removesuffix(".csv"): list(csv.reader(StringIO(text, newline=""), strict=True))
        for name, text in read.items()
    }


def sheets(data: bytes) -> dict[str, list[list[Any]]]:
    book = openpyxl.load_workbook(BytesIO(data))
    return {s.title: [[c.value for c in row] for row in s.rows] for s in book.worksheets}


def by_name(table: list[list[Any]]) -> list[dict[str, Any]]:
    header, *rows = table
    return [dict(zip(header, row, strict=True)) for row in rows]


def test_every_type_of_question_in_csv(farms: Farms) -> None:
    f = farms
    asked = f.ask()
    assert (asked["left_out"], asked["records"]) == (2, None), "Two names: farmer and child"
    f.camp.post.deliver()
    done = f.show(asked["id"])
    assert (done["records"], done["refusals_left_out"], done["cut"]) == (3, 1, 0)
    data = f.get(asked["id"])
    assert done["bytes"] == len(data)
    found = tables(data)
    assert list(found) == ["records", "group-children", "code-book"]
    full, short, wrong = f.full["id"], f.short["id"], f.wrong["id"]
    assert found["records"] == [
        [*META, *COLUMNS],
        [
            *(full, "", "1", "1", "new", *TIMES, f.received(full), "", "1", "0", "0", "", ""),
            # Beans were not a choice yet, so nobody knows. The soil was not asked.
            *("-3", "'=1+1", "-5", "2.5", "2026-12-01", "07:30", "well", "1", "0", ""),
            *("1", "4", "-6.17", "35.74", "12", A, B, C, "1", "-6", "", "007"),
        ],
        [
            *(short, "", "2", "2", "new", *TIMES, f.received(short), "", "1", "0", "0", "", ""),
            *("", "", "", "", "", "", "well", "0", "0", "1", *[""] * 12),
        ],
        [
            *(wrong, "", "2", "1", "review", *TIMES, f.received(wrong), "", "1", "0", "0"),
            *("cows: type; crops: choice", '{"crops":["sorghum"]}'),
            *("many", "", "", "", "", "", "", "0", "0", "0", *[""] * 12),
        ],
    ]
    assert found["group-children"] == [["_id", "_row", "age"], [full, "1", "3"], [full, "2", "5"]]
    for name in ("Neema", "Asha", "Juma"):
        assert name not in str(found)


def test_the_same_in_excel(farms: Farms) -> None:
    f = farms
    found = sheets(f.file(format="xlsx"))
    assert list(found) == ["records", "group-children", "code-book"]
    assert found["records"][0] == [*META, *COLUMNS]
    full = f.full["id"]
    assert found["records"][1] == [
        *(full, None, 1, 1, "new", *TIMES, f.received(full), None, 1, 0, 0, None, None),
        *(-3, "=1+1", "-5", 2.5, "2026-12-01", "07:30", "well", 1, 0, None),
        *(1, 4, -6.17, 35.74, 12, A, B, C, 1, -6, None, "007"),
    ]
    assert found["group-children"] == [["_id", "_row", "age"], [full, 1, 3], [full, 2, 5]]


def test_the_code_book(farms: Farms) -> None:
    [header, *_] = tables(farms.file())["code-book"]
    assert header == [
        *("table", "short_name", "columns", "type", "required", "question_en", "question_sw"),
        *("choices_en", "choices_sw", "limits", "asked_when", "calculation", "identifying"),
        *("left_out", "versions", "about"),
    ]
    rows = by_name(tables(farms.file())["code-book"])
    assert [r["short_name"] for r in rows[:14]] == META
    assert all(r["about"] for r in rows[:16])

    def about(name: str) -> list[dict[str, str]]:
        return [{k: v for k, v in r.items() if v} for r in rows if r["short_name"] == name]

    same = {"table": "records", "required": "0", "identifying": "0", "left_out": "0"}

    def words_of(name: str) -> dict[str, str]:
        return {"question_en": f"The {name}", "question_sw": f"Hii {name}", "short_name": name}

    assert about("yield") == [
        same
        | words_of("yield")
        | {"columns": "yield", "type": "decimal", "limits": '{"min":0}', "versions": "1, 2"}
    ]
    # The words of a choice changed, so both are there. The newest comes first.
    water = same | words_of("water") | {"columns": "water", "type": "single_select"}
    assert about("water") == [
        water
        | {"choices_en": "well = Deep well; river = River"}
        | {"choices_sw": "well = Kisima kirefu; river = Mto", "versions": "2"},
        water
        | {"choices_en": "well = Well; river = River"}
        | {"choices_sw": "well = Kisima; river = Mto", "versions": "1"},
    ]
    [new, _] = about("crops")
    assert new["columns"] == "crops/maize, crops/rice, crops/beans"
    [name] = about("owner_name")
    assert (name["identifying"], name["left_out"]) == ("1", "1")
    assert "columns" not in name
    [double] = about("double")
    assert double["calculation"] == '{"add":[{"answer":"cows"},{"answer":"cows"}]}'
    [children] = about("children")
    assert children["asked_when"] == '{"question":"cows","is":"answered"}'
    [age] = about("age")
    assert (age["table"], age["versions"]) == ("group-children", "1, 2")
    assert about("old")[0]["versions"] == "1"


def test_names_are_there_only_if_asked_for(farms: Farms) -> None:
    f = farms
    made = f.ask(identifying=True)
    assert (made["identifying"], made["left_out"]) == (True, 0)
    f.camp.post.deliver()
    found = tables(f.get(made["id"]))
    [full, short, _] = by_name(found["records"])
    assert (full["owner_name"], short["owner_name"]) == ("Neema Mfano", "")
    assert [r["child_name"] for r in by_name(found["group-children"])] == ["'+Asha", ""]
    [(file, artifact)] = f.camp.run(
        "SELECT f.sensitivity, a.is_sensitive FROM export_artifacts a JOIN files f "
        "ON f.id = a.file_id WHERE a.package_id = :i",
        i=made["id"],
    )
    assert (file, artifact) == ("sensitive", True)
    events = f.camp.run(
        "SELECT action, details FROM audit_events WHERE target_id = :i ORDER BY id", i=made["id"]
    )
    assert [e.action for e in events] == [
        *("record_export.asked", "record_export.names_asked", "record_export.made"),
        "record_export.names_downloaded",
    ]
    said = str(events) + str(f.camp.run("SELECT * FROM jobs WHERE project_id = :p"))
    for private in ("Neema", "Asha", "The farm", "=1+1"):
        assert private not in said
    plain = f.ask()
    f.camp.post.deliver()
    [(level,)] = f.camp.run(
        "SELECT f.sensitivity FROM export_artifacts a JOIN files f ON f.id = a.file_id "
        "WHERE a.package_id = :i",
        i=plain["id"],
    )
    assert level == "project"
    f.get(plain["id"])
    seen = f.camp.run("SELECT action FROM audit_events WHERE target_id = :i", i=plain["id"])
    assert "record_export.names_downloaded" not in {e.action for e in seen}


def test_a_name_in_one_version_is_a_name_in_all(camp: Camp) -> None:
    """In the first version nobody saw that it is a name, so it lies among the other answers."""

    def form(identifier: bool) -> Json:
        more = {"identifier": True} if identifier else {}
        questions = [ask("head", "short_text", **more), ask("rooms", "integer")]
        inside = [ask("called", "short_text", **more), ask("age", "integer")]
        questions.append(ask("people", "repeat_group", questions=inside))
        return {"sections": [{"title": {"en": "Home"}, "questions": questions}]}

    camp.publish("Homes", form(False))
    phone = camp.phone(camp.operator("Juma", "Homes"))
    phone.send(
        phone.record(
            {"head": "Neema", "rooms": 2, "people": [{"called": "Zuhura", "age": 9}]}, "Homes"
        ),
        phone.record({"rooms": 3, "people": "Zuhura and Asha"}, "Homes"),
    )
    camp.publish("Homes", form(True))
    f = Farms.__new__(Farms)
    f.camp, f.form = camp, camp.titles["Homes"]
    found = tables(f.file())
    assert "Neema" not in str(found)
    assert "Zuhura" not in str(found)
    assert {r["rooms"] for r in by_name(found["records"])} == {"2", "3"}
    named = tables(f.file(identifying=True))
    assert {r["head"] for r in by_name(named["records"])} == {"Neema", ""}
    assert [r["called"] for r in by_name(named["group-people"])] == ["Zuhura"]
    assert "Zuhura and Asha" in str(named["records"])


def test_which_records_are_chosen(farms: Farms) -> None:
    f = farms

    def ids(**asked: Any) -> list[tuple[str, str, str]]:
        rows = by_name(tables(f.file(**asked))["records"])
        return [(r["_id"], r["_copy_of"], r["_consent"]) for r in rows]

    full, short, refused, wrong, first = (
        (r["id"], "", "1") for r in (f.full, f.short, f.refused, f.wrong, f.first)
    )
    assert ids() == [full, short, wrong]
    assert ids(refusals=True) == [full, short, (refused[0], "", "0"), wrong]
    both = ids(states=["conflict"])
    assert (both[0], both[1][1]) == (first, f.first["id"])
    assert len(both) == 2
    body = {"keep": both[1][0], "seen": [both[0][0], both[1][0]], "reason": "The later one"}
    f.camp.do(f"records/{f.first['id']}/choose", body)
    assert ids(states=["accepted"]) == [both[1]]
    assert ids(states=["set_aside"]) == [first]


def test_choices_in_words(farms: Farms) -> None:
    f = farms
    for asked, language, expected in (
        ({"choices": "labels"}, "en", ["Well", "Deep well", ""]),
        ({"choices": "labels", "language": "sw"}, "sw", ["Kisima", "Kisima kirefu", ""]),
        ({"language": "sw"}, None, ["well", "well", ""]),
    ):
        made = f.ask(**asked)
        assert made["language"] == language
        f.camp.post.deliver()
        rows = by_name(tables(f.get(made["id"]))["records"])
        assert [r["water"] for r in rows] == expected
    body = {"form": f.form, "format": "csv", "choices": "labels", "language": "fr"}
    refused = f.camp.client.post(f"{f.camp.at}/record-exports", json=body)
    assert (refused.status_code, refused.json()["type"]) == (422, "unknown_language")


def test_the_text_as_it_was_sent_is_never_exported(farms: Farms) -> None:
    f = farms
    f.juma.send(f.juma.record({"farm": "Bahi", "odd": "Zuhura"}, "2", consent=True))
    found = str(tables(f.file(identifying=True)))
    assert "Bahi" in found
    assert "unknown" in found
    assert "Zuhura" not in found


def test_a_record_that_was_too_big_does_not_look_empty(farms: Farms) -> None:
    """A group has 200 rows at most. The answers are then only in the text that is kept apart."""
    f = farms
    rows = [{"age": 3}] * 201
    big = f.juma.record({"cows": 1, "farm": "Bahi", "children": rows}, "2", consent=True)
    empty = f.juma.record({}, "2", consent=True)
    f.juma.send(big)
    f.juma.send(empty)
    for format, read in (("csv", tables), ("xlsx", sheets)):
        made = f.ask(format=format)
        f.camp.post.deliver()
        done = f.show(made["id"])
        assert (done["status"], done["records"], done["incomplete"]) == ("ready", 5, 1)
        found = {r["_id"]: r for r in by_name(read(f.get(made["id"]))["records"])}
        keys = ("_state", "_incomplete", "_faults")
        marks = [[found[r["id"]][k] for k in keys] for r in (big, empty)]
        if format == "csv":
            assert marks == [["review", "1", "too_big"], ["new", "0", ""]]
        else:
            assert marks == [["review", 1, "too_big"], ["new", 0, None]]


def test_a_study_number_and_a_late_record(camp: Camp) -> None:
    id = camp.operator("Juma", "Patients")
    phone = camp.phone(id)
    phone.send(phone.record({"study_number": "007", "weight": 3.5}, "Patients"))
    camp.do(f"operators/{id}/stand-down")
    phone.send(phone.record({"study_number": "=8"}, "Patients"))
    f = Farms.__new__(Farms)
    f.camp, f.form = camp, camp.titles["Patients"]
    rows = by_name(tables(f.file())["records"])
    read = [tuple(r[k] for k in ("_study_number", "_consent", "_late", "weight")) for r in rows]
    assert read == [("007", "", "0", "3.5"), ("'=8", "", "1", "")]


def in_swahili(form: Json) -> Json:
    """The same form with words in both languages, as the builder saves them."""

    def both(one: Json) -> Json:
        names = {"title", "label", "hint"} & one.keys()
        return one | {n: words(one[n]["en"], f"Sw: {one[n]['en']}") for n in names}

    return json.loads(json.dumps(form), object_hook=both)


@pytest.mark.parametrize(
    ("kind", "answers", "expected"),
    [
        ("questionnaire", {"age": 41, "sex": "female"}, {"age": "41", "sex": "Sw: Female"}),
        (
            "observation_checklist",
            {"observed_on": "2026-12-01", "remarks": 'Ng\'ombe wawili, "wakubwa"\nna mbuzi'},
            {"observed_on": "2026-12-01", "remarks": 'Ng\'ombe wawili, "wakubwa"\nna mbuzi'},
        ),
        (
            "record_extraction",
            {"study_number": "007", "record_date": "2026-12-01"},
            {"_study_number": "007", "study_number": "007", "record_date": "2026-12-01"},
        ),
        (
            "interview_guide",
            {"opening": "Maji ni machache, hasa kiangazi", "closing": "- Hapana"},
            {"opening": "Maji ni machache, hasa kiangazi", "closing": "'- Hapana"},
        ),
        (
            "focus_group_guide",
            {"participants": [{"participant": "P1", "role": "moderator"}], "opening": "@wote"},
            {"opening": "'@wote", "closing": ""},
        ),
    ],
)
def test_every_kind_of_form_from_its_start_to_a_file(
    camp: Camp, kind: FormKind, answers: Json, expected: Json
) -> None:
    form = in_swahili(starter(kind).as_json()) | {"languages": ["en", "sw"]}
    asks = form.get("requires_consent")
    form |= {"consent_text": words("May I?", "Naweza?")} if asks else {}
    camp.publish("Fomu", form, kind)
    phone = camp.phone(camp.operator("Juma", "Fomu"))
    f = Farms.__new__(Farms)
    f.camp, f.form = camp, camp.titles["Fomu"]
    empty = tables(f.file())
    assert empty.pop("code-book")
    assert [len(rows) for rows in empty.values()] == [1] * len(empty), "Only the headers"
    phone.send(phone.record(answers, "Fomu", consent=True if asks else None))
    found = tables(f.file(choices="labels", language="sw"))
    [row] = by_name(found["records"])
    assert row["_state"] == "new"
    assert {k: row[k] for k in expected} == expected
    if kind == "focus_group_guide":
        assert found["group-participants"][1:] == [[row["_id"], "1", "P1", "Sw: Moderator"]]


def test_a_question_that_became_a_group_and_a_very_long_answer(camp: Camp) -> None:
    """The operator still has the first version when the second is published."""

    def form(*questions: Json) -> Json:
        return {"sections": [{"title": {"en": "Home"}, "questions": list(questions)}]}

    camp.publish("Homes", form(ask("kids", "short_text"), ask("story", "long_text")))
    id = camp.operator("Juma", "Homes")
    phone = camp.phone(id)
    group = ask("kids", "repeat_group", questions=[ask("age", "integer")])
    camp.publish("Homes", form(group))
    story = "maneno " * 5_000  # 35,000 letters. An Excel cell holds 32,767.
    phone.send(phone.record({"kids": "Wawili", "story": story}, "Homes"))
    camp.give(id, "Homes", 2)
    phone.forms = {str(x["number"]): x["id"] for x in phone.me().json()["forms"]}
    phone.send(phone.record({"kids": [{"age": 3}]}, "2"))
    phone.send(phone.record({"kids": []}, "2"))
    f = Farms.__new__(Farms)
    f.camp, f.form = camp, camp.titles["Homes"]
    for format, read, cut in (("csv", tables, 0), ("xlsx", sheets, 1)):
        made = f.ask(format=format)
        camp.post.deliver()
        assert f.show(made["id"])["cut"] == cut
        found = read(f.get(made["id"]))
        rows = [
            [str(r[k] or "") for k in ("_version", "kids", "story")]
            for r in by_name(found["records"])
        ]
        assert [r[:2] for r in rows] == [["1", "Wawili"], ["2", ""], ["2", ""]]
        assert rows[0][2] == story if not cut else rows[0][2].endswith("has all of it.]")
        assert [str(r["age"]) for r in by_name(found["group-kids"])] == ["3"]


# Asking


def test_the_same_wish_makes_one_export(farms: Farms) -> None:
    f = farms
    states = ["flagged", "accepted", "review", "new"]
    first, second = f.ask(), f.ask(states=states)
    assert first["id"] == second["id"]
    other = f.ask(format="xlsx")
    assert other["id"] != first["id"]
    f.camp.post.deliver()
    # A new wish after the first is done, but the same request sent again is still the first.
    at, body = f"{f.camp.at}/record-exports", {"form": f.form, "format": "csv"}
    key = {"Idempotency-Key": uuid4().hex}
    third, again = (f.camp.client.post(at, json=body, headers=key).json()["id"] for _ in range(2))
    assert third == again
    assert third not in (first["id"], other["id"])
    listed = f.camp.client.get(at, params={"form": f.form}).json()["items"]
    assert [e["id"] for e in listed] == [third, other["id"], first["id"]]
    none = f.camp.client.get(at, params={"form": f.camp.titles["House"]}).json()["items"]
    assert none == []


def test_what_cannot_be_asked(farms: Farms, monkeypatch: pytest.MonkeyPatch) -> None:
    f = farms
    draft = f.camp.do("instruments", {"kind": "questionnaire", "title": "Only a draft"})["id"]
    at = f"{f.camp.at}/record-exports"
    asked: list[tuple[Json, int, str | None]] = [
        ({"form": draft, "format": "csv"}, 404, "form_not_found"),
        ({"form": str(uuid4()), "format": "csv"}, 404, "form_not_found"),
        ({"form": f.form, "format": "sav"}, 422, None),
        ({"form": f.form, "format": "csv", "states": []}, 422, None),
        ({"form": f.form, "format": "csv", "states": ["gone"]}, 422, None),
    ]
    for body, status, type in asked:
        refused = f.camp.client.post(at, json=body)
        assert refused.status_code == status, refused.text
        assert type is None or refused.json()["type"] == type
    monkeypatch.setattr(records, "MOST_COLUMNS", 20)
    refused = f.camp.client.post(at, json={"form": f.form, "format": "xlsx"})
    assert refused.json()["type"] == "too_many_columns"
    monkeypatch.setattr(records, "MOST_CELLS", 100)  # Three records of 36 columns are 108.
    made = f.ask()
    f.camp.post.deliver()
    done = f.show(made["id"])
    assert (done["status"], done["error"]) == ("failed", records.TOO_MANY)
    refused = f.camp.client.get(f"{at}/{made['id']}/download")
    assert (refused.status_code, refused.json()["type"]) == (409, "export_not_ready")
    monkeypatch.setattr(records, "MOST_CELLS", 110)  # The two children are 6 more: 114.
    made = f.ask()
    f.camp.post.deliver()
    assert f.show(made["id"])["error"] == records.TOO_MANY
    monkeypatch.setattr(records, "MOST_CELLS", 114)
    assert f.file()


# Jobs that stop


def stored(farms: Farms) -> list[str]:
    return [key for key in store.stored() if key.startswith("files/")]


def files_of(farms: Farms) -> list[str]:
    rows = farms.camp.run("SELECT storage_key FROM files WHERE project_id = :p AND kind = 'export'")
    return [r[0] for r in rows]


def test_a_job_that_runs_twice_makes_one_file(farms: Farms) -> None:
    f = farms
    made = f.ask()
    [id] = f.camp.post.waiting
    f.camp.post.deliver()
    before = f.show(made["id"])
    again = "UPDATE jobs SET status = 'queued', attempts = 0, finished_at = NULL WHERE id = :i"
    f.camp.run(again, i=id)
    jobs.run(id)
    assert f.show(made["id"]) == before
    assert stored(f) == files_of(f)
    assert len(stored(f)) == 1


@pytest.mark.parametrize("where", ["before the file is stored", "after it", "while saving"])
def test_a_job_that_stops_halfway_leaves_one_file(
    farms: Farms, monkeypatch: pytest.MonkeyPatch, where: str
) -> None:
    f = farms
    made = f.ask()
    [id] = f.camp.post.waiting
    real_keep, real_add = large_files.keep, large_files.add
    stops = [True]

    def keep(*given: Any) -> Any:
        if stops and where == "before the file is stored":
            raise RuntimeError(f"stopped {stops.pop()}")
        kept = real_keep(*given)
        if stops and where == "after it":
            raise RuntimeError(f"stopped {stops.pop()}")
        return kept

    def add(*given: Any, **other: Any) -> None:
        real_add(*given, **other)
        if stops:
            raise RuntimeError(f"stopped {stops.pop()}")

    monkeypatch.setattr(large_files, "keep", keep)
    monkeypatch.setattr(large_files, "add", add)
    jobs.run(id)
    assert f.show(made["id"])["status"] == "preparing"
    assert files_of(f) == []
    # In between, another record arrives. The second try reads everything again.
    f.juma.send(f.juma.record({"farm": "Late"}, "2", consent=True))
    f.camp.run("UPDATE jobs SET not_before = NULL WHERE id = :i", i=id)
    jobs.run(id)
    done = f.show(made["id"])
    assert (done["status"], done["records"]) == ("ready", 4)
    assert stored(f) == files_of(f)
    assert len(stored(f)) == 1


def test_a_worker_that_was_thought_dead_changes_nothing(
    farms: Farms, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It wakes up after another one has finished the same job."""
    f = farms
    made = f.ask()
    [id] = f.camp.post.waiting
    real, asleep = large_files.keep, [True]

    def keep(*given: Any) -> Any:
        kept = real(*given)
        if asleep:
            asleep.pop()
            f.camp.run("UPDATE jobs SET status = 'queued', not_before = NULL WHERE id = :i", i=id)
            jobs.run(id)
        return kept

    monkeypatch.setattr(large_files, "keep", keep)
    jobs.run(id)
    assert f.show(made["id"])["status"] == "ready"
    assert stored(f) == files_of(f)
    assert len(stored(f)) == 1
    assert len(tables(f.get(made["id"]))["records"]) == 4


def test_a_job_that_never_works_says_so(farms: Farms, monkeypatch: pytest.MonkeyPatch) -> None:
    f = farms
    made = f.ask()
    [id] = f.camp.post.waiting

    def add(*_: Any, **__: Any) -> None:
        raise RuntimeError("no")

    monkeypatch.setattr(large_files, "add", add)
    for _ in range(3):
        f.camp.run("UPDATE jobs SET not_before = NULL WHERE id = :i", i=id)
        jobs.run(id)
    done = f.show(made["id"])
    assert (done["status"], done["error"]) == ("failed", service.NOT_MADE)
    assert stored(f) == []


def test_a_job_that_is_lost_is_not_waited_for_for_ever(farms: Farms) -> None:
    f = farms
    made = f.ask()
    f.camp.run("UPDATE jobs SET status = 'failed', finished_at = now() WHERE project_id = :p")
    assert f.show(made["id"])["status"] == "failed"


# One steady view, page by page


def test_what_arrives_while_it_reads_is_not_in_it(
    farms: Farms, monkeypatch: pytest.MonkeyPatch
) -> None:
    f = farms
    monkeypatch.setattr(reading, "PAGE", 2)
    wanted = reading.Wanted(UUID(f.form), ("new", "review", "accepted"), refusals=True)
    seen: list[str] = []
    with transaction(project=f.camp.project, steady=True) as db:
        assert reading.how_many(db, f.camp.project, wanted) == reading.HowMany(4, 0, 0)
        for record in reading.every_record(db, f.camp.project, wanted):
            seen.append(str(record.id))
            if len(seen) == 1:
                f.juma.send(f.juma.record({"farm": "New"}, "2", consent=True))
                body = {"decision": "set_aside", "reason": "x"}
                f.camp.do(f"records/{f.wrong['id']}/review", body)
    assert seen == [r["id"] for r in (f.full, f.short, f.refused, f.wrong)]
    with transaction(project=f.camp.project) as db:
        level = db.execute(text("SHOW transaction_isolation")).scalar_one()
        assert level == "read committed", "The next user of the connection has the usual one"
        assert reading.how_many(db, f.camp.project, wanted) == reading.HowMany(4, 0, 0), (
            "One came and one went"
        )


# Who may


def test_nobody_else_gets_it(farms: Farms, researcher: Researcher) -> None:
    f = farms
    made = f.ask(identifying=True)
    f.camp.post.deliver()
    other = researcher(f"export-{uuid4().hex[:8]}@example.com")
    title = {"title": "Maize", "starting_point": "topic"}
    own = f"/api/v1/projects/{other.post('/api/v1/projects', json=title).json()['id']}"
    body = {"form": f.form, "format": "csv"}
    for at in (f.camp.at, own):
        assert other.post(f"{at}/record-exports", json=body).status_code == 404
        for way in (made["id"], f"{made['id']}/download"):
            assert other.get(f"{at}/record-exports/{way}").status_code == 404
    assert other.get(f"{f.camp.at}/record-exports").status_code == 404
    assert other.get(f"{own}/record-exports").json()["items"] == []
    for way in (f"record-exports/{made['id']}", f"record-exports/{made['id']}/download"):
        assert f.juma.client.get(f"{f.camp.at}/{way}").status_code == 401, "A phone"
    # Not as an export of a document, and not as a file by its own ID either.
    [(file,)] = f.camp.run("SELECT id FROM files WHERE project_id = :p AND kind = 'export'")
    for way in (f"exports/{made['id']}", f"exports/{made['id']}/pdf", f"files/{file}"):
        assert f.camp.client.get(f"{f.camp.at}/{way}").status_code == 404
    assert f.camp.client.get(f"{f.camp.at}/files/{file}/download").status_code == 404


def test_the_owner_looks_but_gets_no_names(farms: Farms, boss: Boss) -> None:
    f = farms
    plain, named = f.ask(), f.ask(identifying=True)
    f.camp.post.deliver()
    look = f"/api/look{f.camp.at}/record-exports"
    assert boss.client.post(look, json={"form": f.form, "format": "csv"}).status_code in (404, 405)
    assert len(boss.client.get(look).json()["items"]) == 2
    link = boss.client.get(f"{look}/{plain['id']}/download")
    assert link.status_code == 200
    found = str(tables(httpx.get(link.json()["url"]).content))
    assert "Neema" not in found
    refused = boss.client.get(f"{look}/{named['id']}/download")
    assert refused.status_code == 404
    # Also if the code forgot to ask: the database itself does not show the owner that file.
    made = create_engine(settings().view_url.get_secret_value())
    with made.connect() as c:
        act(c, None, f.camp.project)
        rows = c.execute(text("SELECT sensitivity FROM files WHERE kind = 'export'")).scalars()
        assert list(rows) == ["project"]
    made.dispose()


def test_the_owner_gets_no_file_from_before_a_question_was_marked(farms: Farms, boss: Boss) -> None:
    f = farms
    old = f.ask()
    f.camp.post.deliver()
    look = f"/api/look{f.camp.at}/record-exports"
    assert boss.client.get(f"{look}/{old['id']}/download").status_code == 200
    later = farm(2)
    marked = next(q for s in later["sections"] for q in s["questions"] if q["key"] == "farm")
    marked["identifier"] = True
    f.camp.publish("Farm", later)
    assert boss.client.get(f"{look}/{old['id']}/download").status_code == 404
    assert f.get(old["id"]), "The researcher still has it"
    new = f.ask()
    f.camp.post.deliver()
    assert boss.client.get(f"{look}/{new['id']}/download").status_code == 200


def test_row_security_hides_exports_of_other_studies(farms: Farms) -> None:
    f = farms
    f.file()
    for project, count in ((None, 0), (uuid4(), 0), (f.camp.project, 1)):
        for table in ("export_packages", "export_artifacts"):
            with engine().connect() as c:
                act(c, None, project)
                seen = c.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()  # noqa: S608
                assert seen == count, table


def test_a_file_with_names_has_no_checksum_that_can_be_guessed(farms: Farms) -> None:
    digests = []
    for names in (True, True):
        made = farms.ask(identifying=names)
        farms.camp.post.deliver()
        query = "SELECT sha256 FROM export_artifacts WHERE package_id = :i"
        digests.append(farms.camp.run(query, i=made["id"])[0][0])
    assert digests[0] != digests[1], "The same names never make the same file"


def test_a_form_with_too_many_versions_is_refused_before_it_is_read(
    farms: Farms, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(records, "MOST_PIECES", 10)
    monkeypatch.setattr(records, "_versions", None)
    body = {"form": farms.form, "format": "csv"}
    refused = farms.camp.client.post(f"{farms.camp.at}/record-exports", json=body)
    assert (refused.status_code, refused.json()["type"]) == (409, "form_too_large")
