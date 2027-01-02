"""Forms on a real database: saving, publishing, and who may do what."""

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError, ProgrammingError

from conftest import Researcher
from core.database import engine, transaction
from core.problems import Problem
from core.test_files import project
from core.test_separation import act
from modules.instruments import service
from modules.instruments.form_rules import look

pytestmark = pytest.mark.database
Json = dict[str, Any]
PARTS = ("instrument_sections", "instrument_questions", "choice_options", "question_components")
WELLS: Json = {
    "languages": ["en", "sw"],
    "requires_consent": True,
    "consent_text": {"en": "May I ask you?", "sw": "Naomba kukuuliza?"},
    "sections": [
        {
            "title": {"en": "Home", "sw": "Nyumbani"},
            "questions": [
                {
                    "key": "source",
                    "type": "single_select",
                    "label": {"en": "Where is the water from?", "sw": "Maji yanatoka wapi?"},
                    "hint": {"en": "Read all of them", "sw": "Soma yote"},
                    "required": True,
                    "options": [
                        {"value": "well", "label": {"en": "Well", "sw": "Kisima"}},
                        {"value": "river", "label": {"en": "River", "sw": "Mto"}},
                    ],
                },
                {
                    "key": "wells",
                    "type": "repeat_group",
                    "label": {"en": "Each well", "sw": "Kila kisima"},
                    "relevance": {"question": "source", "is": "equals", "value": "well"},
                    "questions": [
                        {
                            "key": "depth",
                            "type": "decimal",
                            "label": {"en": "Depth", "sw": "Kina"},
                            "constraints": {"min": 0, "max": 99.5},
                        }
                    ],
                },
            ],
        },
        {
            "title": {"en": "Sums", "sw": "Jumla"},
            "relevance": {"not": {"question": "source", "is": "equals", "value": "river"}},
            "questions": [
                {
                    "key": "metres",
                    "type": "calculated",
                    "label": {"en": "All metres", "sw": "Mita zote"},
                    "calculation": {"round": [{"sum_of": ["wells", "depth"]}, 1]},
                }
            ],
        },
    ],
}


@dataclass
class Bench:
    client: TestClient
    at: str

    @property
    def project(self) -> UUID:
        return UUID(self.at.split("/")[-1])

    def make(self, **other: Any) -> Json:
        body = {"kind": "questionnaire", "title": "Wells"} | other
        made = self.client.post(f"{self.at}/instruments", json=body)
        assert made.status_code == 201, made.text
        return made.json()

    def save(self, form: Json, definition: Json, **other: Any) -> Response:
        body = {"title": "Wells", "definition": definition} | other
        match = {"If-Match": str(form["draft"]["row_version"])}
        return self.client.put(f"{self.of(form)}/draft", json=body, headers=match)

    def of(self, form: Json) -> str:
        return f"{self.at}/instruments/{form['id']}"

    def saved(self, **other: Any) -> Json:
        done = self.save(self.make(), WELLS, **other)
        assert done.status_code == 200, done.text
        return done.json()

    def publish(self, form: Json) -> Response:
        draft = form["draft"]
        match = {"If-Match": str(draft["row_version"])}
        at = f"{self.of(form)}/versions/{draft['number']}/publish"
        return self.client.post(at, headers=match)

    def part(self, kind: str, content: str, **details: Any) -> str:
        body = {"kind": kind, "content": content, "details": details}
        return self.client.post(f"{self.at}/research", json=body).json()["id"]


@pytest.fixture
def bench(researcher: Researcher) -> Bench:
    client = researcher(f"forms-{uuid4().hex[:8]}@example.com")
    return Bench(client, project(client).removesuffix("/files"))


def test_a_form_comes_back_exactly_as_it_was_saved(bench: Bench) -> None:
    form = bench.saved()
    assert form["draft"]["definition"] == WELLS
    assert (form["draft"]["number"], form["published"]) == (1, [])
    again = bench.save(form, WELLS | {"sections": WELLS["sections"][:1]}, title="Deep wells").json()
    assert len(again["draft"]["definition"]["sections"]) == 1
    [line] = bench.client.get(f"{bench.at}/instruments").json()["items"]
    assert (line["title"], line["draft_number"], line["published_number"]) == (
        "Deep wells",
        1,
        None,
    )


def test_an_unfinished_draft_can_be_saved(bench: Bench) -> None:
    bare: Json = {"key": "a", "type": "calculated", "label": {}}
    unfinished: Json = {"languages": ["en"], "sections": [{"title": {}, "questions": [bare]}]}
    done = bench.save(bench.make(), unfinished)
    assert done.json()["draft"]["definition"] == unfinished
    found = bench.client.get(f"{bench.of(done.json())}/draft/check").json()
    assert [p["code"] for p in found["problems"]] == [
        *("title_missing", "label_missing", "calculation_missing")
    ]
    assert found["can_publish"] is False
    refused = bench.publish(done.json())
    assert (refused.status_code, refused.json()["type"]) == (409, "form_not_ready")
    assert refused.json()["detail"] == (
        "Section 1 has no title in English. There is more to put right: 2."
    )


def test_a_late_save_is_refused_and_loses_nothing(bench: Bench) -> None:
    first = bench.make()
    kept = bench.save(first, WELLS).json()
    late = bench.save(first, {"sections": []})
    assert (late.status_code, late.json()["type"]) == (412, "changed_elsewhere")
    assert bench.client.get(bench.of(kept)).json() == kept


def test_what_the_database_cannot_keep_is_said_in_words(bench: Bench) -> None:
    form = bench.saved()
    question = WELLS["sections"][0]["questions"][0]
    for code, questions in (
        ("bad_key", [question | {"key": "Source"}]),
        ("duplicate_key", [question, question]),
        ("duplicate_option", [question | {"options": [question["options"][0]] * 2}]),
    ):
        section = WELLS["sections"][0] | {"questions": questions}
        refused = bench.save(form, WELLS | {"sections": [section]})
        assert (refused.status_code, refused.json()["type"]) == (422, code)
        assert "Where is the water from?" in refused.json()["detail"]
    assert bench.client.get(bench.of(form)).json() == form


@pytest.mark.parametrize("letter", ["\\u0000", "\\ud800"])
def test_letters_that_cannot_be_saved_are_refused(bench: Bench, letter: str) -> None:
    form = bench.make()
    question = '{"key": "a", "type": "integer", "label": {"en": "%s"}}'
    places = [
        '{"title": "%s", "definition": {"sections": []}}',
        '{"title": "T", "definition": {"sections": [{"questions": [' + question + "]}]}}",
        '{"title": "T", "definition": {"consent_text": {"%s": "a"}}}',
        '{"title": "T", "definition": {"sections": []}, "serves": {"%s": []}}',
    ]
    headers = {"If-Match": "1", "Content-Type": "application/json"}
    for body in places:
        sent = body % letter
        refused = bench.client.put(f"{bench.of(form)}/draft", content=sent, headers=headers)
        assert refused.status_code == 422, sent
    made = f'{{"kind": "questionnaire", "title": "a{letter}"}}'
    refused = bench.client.post(f"{bench.at}/instruments", content=made, headers=headers)
    assert refused.status_code == 422


# Publishing


def test_a_published_version_is_final_and_its_checksum_can_be_worked_out(bench: Bench) -> None:
    form = bench.saved()
    done = bench.publish(form).json()
    [line] = done["published"]
    assert (done["draft"], line["number"], line["retired_at"]) == (None, 1, None)
    shown = bench.client.get(f"{bench.of(form)}/versions/1").json()
    assert shown["definition"] == WELLS
    words = json.dumps(WELLS, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert shown["checksum"] == line["checksum"] == sha256(words.encode()).hexdigest()

    answers = {"source": "well", "wells": [{"depth": 4.25}, {"depth": 10}]}
    seen = look(shown["definition"], answers, True, "2026-12-30")
    # 4.25 + 10 = 14.25, and a half goes up: 14.3.
    assert (seen.values["metres"], seen.faults) == (14.3, [])

    assert bench.save(form, WELLS).json()["type"] == "no_draft"
    assert bench.client.get(f"{bench.of(form)}/draft/check").status_code == 404
    assert bench.client.get(f"{bench.of(form)}/versions/2").status_code == 404


def test_frozen_rows_refuse_every_change(bench: Bench, owner: Engine) -> None:
    aim = bench.part("objective", "To compare wells.")
    form = bench.saved(serves={"source": [aim]})
    bench.publish(form)
    bench.client.post(f"{bench.of(form)}/draft")
    where = {"p": bench.project}
    published = "(SELECT id FROM instrument_versions WHERE status = 'published')"
    draft = "(SELECT id FROM instrument_versions WHERE status = 'draft')"
    tries = [
        "UPDATE instrument_versions SET gps_enabled = true WHERE status = 'published'",
        "UPDATE instrument_versions SET status = 'draft', published_at = NULL, "
        "published_by = NULL, definition_sha256 = NULL WHERE status = 'published'",
    ]
    for table in PARTS:
        tries += [
            f"UPDATE {table} SET created_at = now() WHERE version_id = {published}",  # noqa: S608
            f"UPDATE {table} SET version_id = {draft} WHERE version_id = {published}",  # noqa: S608
            f"UPDATE {table} SET version_id = {published} WHERE version_id = {draft}",  # noqa: S608
            f"DELETE FROM {table} WHERE version_id = {published}",  # noqa: S608
        ]
    tries.append(
        "INSERT INTO instrument_sections (id, project_id, version_id, title, position) "  # noqa: S608
        f"VALUES (uuidv7(), :p, {published}, '{{}}', 9)"
    )
    for sql in tries:
        with engine().connect() as c:
            act(c, None, bench.project)
            with pytest.raises(DBAPIError, match="cannot change"):
                c.execute(text(sql), where if ":p" in sql else {})
    # The app may not delete a version at all, and even the owner cannot delete this one.
    gone = "DELETE FROM instrument_versions WHERE project_id = :p AND status = 'published'"
    with engine().connect() as c, pytest.raises(ProgrammingError, match="permission denied"):
        c.execute(text(gone), where)
    with owner.connect() as c, pytest.raises(DBAPIError, match="cannot change"):
        c.execute(text(gone), where)
    with engine().connect() as c:
        act(c, None, bench.project)
        retire = "UPDATE instrument_versions SET retired_at = now() WHERE status = 'published'"
        assert c.execute(text(retire)).rowcount == 1


def test_a_part_cannot_say_it_belongs_to_another_version(bench: Bench) -> None:
    """Or a new choice could be slipped into a published question by naming the draft."""
    form = bench.saved()
    bench.publish(form)
    bench.client.post(f"{bench.of(form)}/draft")
    add = """INSERT INTO choice_options
        (id, project_id, version_id, question_id, value, label, position)
        SELECT uuidv7(), q.project_id, d.id, q.id, 'new', '{}', 9
        FROM instrument_questions q JOIN instrument_versions v ON v.id = q.version_id
        JOIN instrument_versions d ON d.instrument_id = v.instrument_id AND d.status = 'draft'
        WHERE v.status = 'published' AND q.question_key = 'source'"""
    with engine().connect() as c:
        act(c, None, bench.project)
        with pytest.raises(DBAPIError, match="fk_choice_options_question_id"):
            c.execute(text(add))


def published_events(owner: Engine, project: UUID) -> int:
    count = (
        "SELECT count(*) FROM audit_events WHERE project_id = :p AND action = 'form.published' "
        "AND details = '{}' AND target_kind = 'instrument_version'"
    )
    with owner.connect() as c:
        return c.execute(text(count), {"p": project}).scalar_one()


def test_publishing_twice_does_it_once(bench: Bench, owner: Engine) -> None:
    form = bench.saved()
    first, second = bench.publish(form), bench.publish(form)
    assert (first.status_code, second.status_code) == (200, 200)
    assert first.json() == second.json()
    assert published_events(owner, bench.project) == 1
    # Someone who was looking at an older draft did not see what was published.
    old = form | {"draft": form["draft"] | {"row_version": 1}}
    assert bench.publish(old).status_code == 412


def test_publishing_at_the_same_moment_does_it_once(bench: Bench, owner: Engine) -> None:
    form = bench.saved()
    me = UUID(bench.client.get("/api/v1/me").json()["id"])

    def press(_: int) -> int:
        with transaction(user=me, project=bench.project) as db:
            version = form["draft"]["row_version"]
            done = service.publish(db, bench.project, me, UUID(form["id"]), 1, version)
            return len(done.published)

    with ThreadPoolExecutor(4) as pool:
        assert list(pool.map(press, range(4))) == [1, 1, 1, 1]
    assert published_events(owner, bench.project) == 1


def test_a_save_and_a_publish_at_the_same_moment(bench: Bench) -> None:
    """Whichever is first, nothing is published that the other person did not see."""
    form = bench.saved()

    def act_now(which: str) -> int:
        return (bench.publish(form) if which == "publish" else bench.save(form, WELLS)).status_code

    with ThreadPoolExecutor(2) as pool:
        published, saved = pool.map(act_now, ["publish", "save"])
    assert (published, saved) in {(200, 409), (412, 200)}


def test_a_new_version_starts_as_a_copy(bench: Bench) -> None:
    aim, other = (bench.part("objective", f"To compare {w}.") for w in ("wells", "rivers"))
    form = bench.saved(serves={"source": [aim, other], "metres": [aim]})
    at = f"{bench.of(form)}/draft"
    assert bench.client.post(at).json()["type"] == "draft_waiting"
    bench.publish(form)
    assert bench.client.delete(f"{bench.at}/research/{other}").status_code == 204
    headers = {"Idempotency-Key": "one"}
    second = bench.client.post(at, headers=headers).json()
    assert bench.client.post(at, headers=headers).json() == second
    assert second["draft"]["number"] == 2
    assert second["draft"]["definition"] == WELLS
    assert second["draft"]["serves"] == {"source": [aim], "metres": [aim]}, "One was removed"
    changed = WELLS | {"sections": WELLS["sections"][:1]}
    third = bench.save(second, changed).json()
    done = bench.publish(third).json()
    assert [v["number"] for v in done["published"]] == [2, 1]
    old = bench.client.get(f"{bench.of(form)}/versions/1").json()
    assert (old["definition"], old["serves"]["source"]) == (WELLS, [aim, other])


# What a question is for


def test_coverage_follows_the_study(bench: Bench) -> None:
    aim = bench.part("objective", "To compare wells.", scope="specific")
    why = bench.part("question", "Which wells are dry?", objective_id=aim)
    depth = bench.part("variable", "Depth in metres", name="depth")
    form = bench.saved(serves={"source": [why, why]})
    assert form["draft"]["serves"] == {"source": [why]}
    found = bench.client.get(f"{bench.of(form)}/draft/check").json()
    assert (found["can_publish"], found["problems"]) == (True, [])
    assert {c["component_id"]: c["served"] for c in found["coverage"]} == {
        aim: True,
        why: True,
        depth: False,
    }
    assert [(a["code"], a["key"]) for a in found["advice"]] == [
        ("variable_unserved", None),
        ("serves_nothing", "depth"),
        ("serves_nothing", "metres"),
    ]


def test_a_removed_part_does_not_stop_a_save_but_a_strange_one_does(bench: Bench) -> None:
    aim = bench.part("objective", "To compare wells.")
    theme = bench.part("literature_theme", "Water")
    form = bench.saved(serves={"source": [aim]})
    for wrong in (theme, str(uuid4())):
        refused = bench.save(form, WELLS, serves={"source": [wrong]})
        assert (refused.status_code, refused.json()["type"]) == (404, "part_not_found")
    assert bench.save(form, WELLS, serves={"nobody": [aim]}).json()["type"] == "unknown_question"
    bench.client.delete(f"{bench.at}/research/{aim}")
    assert bench.save(form, WELLS, serves={"source": [aim]}).json()["draft"]["serves"] == {}


# Putting away, and making


def test_a_form_can_be_put_away_and_brought_back(bench: Bench) -> None:
    form = bench.saved()
    for _ in range(2):
        away = bench.client.post(f"{bench.of(form)}/archive").json()
        assert away["archived_at"]
    assert bench.save(form, WELLS).json()["type"] == "form_archived"
    assert bench.publish(form).json()["type"] == "form_archived"
    back = bench.client.post(f"{bench.of(form)}/bring-back").json()
    assert back == form
    assert bench.publish(form).status_code == 200


def test_making_twice_with_one_key_makes_one(bench: Bench) -> None:
    body = {"kind": "focus_group_guide", "title": "Talks", "starter": True}
    at, headers = f"{bench.at}/instruments", {"Idempotency-Key": "a"}
    first, second = (bench.client.post(at, json=body, headers=headers) for _ in range(2))
    assert first.json() == second.json()
    assert len(bench.client.get(at).json()["items"]) == 1
    [group] = first.json()["draft"]["definition"]["sections"][0]["questions"]
    assert [q["key"] for q in group["questions"]] == ["participant", "role"]


def test_a_study_has_a_most_number_of_forms(bench: Bench, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "MOST_FORMS", 1)
    bench.make()
    me = UUID(bench.client.get("/api/v1/me").json()["id"])
    body = service.NewInstrument(kind="questionnaire", title="Two")
    with (
        pytest.raises(Problem, match="too_many_forms"),
        transaction(user=me, project=bench.project) as db,
    ):
        service.make(db, bench.project, me, body)
