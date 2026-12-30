"""The reference library on a real database. The suppliers are replaced by written replies."""

from dataclasses import dataclass
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from conftest import Post, Researcher
from core.test_files import project
from finishing_for_tests import while_it_finishes
from modules.references import checking, search
from modules.references.regions import guess
from modules.references.test_checking import APA, DOWN, plain, world
from modules.references.web import Reply

database = pytest.mark.database
plain = plain  # Runs for every test here: nothing is really asked.
REAL = {
    "title": "Water points and school attendance in rural Dodoma",
    "authors": [{"family": "Mushi", "given": "Juma"}, {"family": "Ally", "given": "Hawa"}],
    "year": 2019,
}


@dataclass
class Shelf:
    client: TestClient
    post: Post
    at: str

    def add(self, **details: Any) -> dict[str, Any]:
        made = self.client.post(f"{self.at}/references", json={"details": REAL | details})
        assert made.status_code == 201, made.text
        assert made.json()["verification"] == "unverified", "Nobody has looked yet"
        assert made.json()["checking"] == "checking"
        self.post.deliver()
        return self.show(made.json()["id"])

    def show(self, id: str) -> dict[str, Any]:
        return self.client.get(f"{self.at}/references/{id}").json()


def knows(monkeypatch: pytest.MonkeyPatch, **wrong: Reply | Exception) -> None:
    suppliers = world(**wrong).suppliers
    monkeypatch.setattr(search, "all_suppliers", lambda: suppliers)
    monkeypatch.setattr(checking, "all_suppliers", lambda: suppliers)


@pytest.fixture
def shelf(researcher: Researcher, post: Post, monkeypatch: pytest.MonkeyPatch) -> Shelf:
    knows(monkeypatch)
    client = researcher(f"shelf-{uuid4().hex[:8]}@example.com")
    return Shelf(client, post, project(client).removesuffix("/files"))


@pytest.mark.parametrize(
    ("title", "abstract", "region"),
    [
        ("Dry wells in Dodoma", None, "tanzania"),
        ("Malaria in Kenya and Tanzania", None, "tanzania"),
        ("Malaria in rural Uganda", "Compared with Tanzania.", "east_africa"),
        ("Anaemia in pregnancy", "A survey in northern Ghana.", "africa"),
        ("Stroke in African Americans", None, None),
        ("Tangail sarees", None, None),
        ("Deep learning", "", None),
    ],
)
def test_the_place_is_guessed_from_the_words(
    title: str, abstract: str | None, region: str | None
) -> None:
    assert guess(title, abstract) == region


@database
def test_a_real_source_is_verified_and_completed(shelf: Shelf) -> None:
    kept = shelf.add()
    assert (kept["verification"], kept["checking"], kept["region"]) == (
        "verified",
        None,
        "tanzania",
    )
    assert (kept["details"]["doi"], kept["details"]["venue"]) == (
        "10.5555/wells.1",
        "Journal of Water",
    ), "What was empty is filled in from the real one"


@database
def test_a_made_up_source_is_never_verified(shelf: Shelf) -> None:
    title = "Magic pumps and their effect on groundwater in every village"
    made_up = shelf.add(title=title, doi="10.5555/never.1")
    assert made_up["verification"] == "not_found"
    held = shelf.client.post(f"{shelf.at}/references/{made_up['id']}/held", json={}).json()
    assert held["verification"] == "user_provided", "Their own word, and not ours"


@database
def test_a_wrong_doi_is_not_verified(shelf: Shelf) -> None:
    wrong = shelf.add(doi="10.1038/nature14539")
    assert wrong["verification"] == "different"
    real = shelf.client.post(f"{shelf.at}/references/{wrong['id']}/take-real").json()
    assert real["details"]["title"] == wrong["real"]["title"]
    shelf.post.deliver()
    assert shelf.show(wrong["id"])["verification"] == "verified"


@database
def test_nobody_can_say_that_a_source_is_verified(shelf: Shelf) -> None:
    body = {"details": REAL, "verification": "verified"}
    assert shelf.client.post(f"{shelf.at}/references", json=body).status_code == 422
    bad = {"details": REAL | {"url": "javascript:alert(1)"}}
    assert shelf.client.post(f"{shelf.at}/references", json=bad).status_code == 422


@database
def test_a_silent_supplier_is_not_a_no(shelf: Shelf, monkeypatch: pytest.MonkeyPatch) -> None:
    knows(monkeypatch, openalex=DOWN, crossref=DOWN, scholar=DOWN)
    unsure = shelf.add()
    assert unsure["verification"] == "unverified"
    assert {m["supplier"] for m in unsure["missing"]} == {
        "openalex",
        "crossref",
        "semantic_scholar",
    }
    knows(monkeypatch)
    asked = shelf.client.post(f"{shelf.at}/references/{unsure['id']}/check")
    assert asked.status_code == 202
    shelf.post.deliver()
    assert shelf.show(unsure["id"])["verification"] == "verified"


@database
def test_a_changed_source_must_be_checked_again(shelf: Shelf) -> None:
    kept = shelf.add()
    at = f"{shelf.at}/references/{kept['id']}"
    body = {"details": kept["details"] | {"year": 2011}, "region": "tanzania"}
    match = {"If-Match": str(kept["row_version"])}
    changed = shelf.client.put(at, json=body, headers=match)
    assert changed.json()["verification"] == "unverified"
    shelf.post.deliver()
    after = shelf.show(kept["id"])
    assert after["verification"] == "different"
    assert [d["fact"] for d in after["differences"]] == ["year"]
    assert shelf.client.put(at, json=body, headers=match).status_code == 412


@database
def test_a_pasted_list_is_added_line_by_line(shelf: Shelf) -> None:
    text = f"{APA}\n\nno idea what this is\n{APA}"
    done = shelf.client.post(f"{shelf.at}/references/written", json={"text": text})
    assert done.json() == {"added": 1, "already": 1, "unreadable": ["no idea what this is"]}
    shelf.post.deliver()
    [kept] = shelf.client.get(f"{shelf.at}/references").json()["items"]
    assert kept["verification"] == "verified"
    again = {"details": kept["details"]}
    assert shelf.client.post(f"{shelf.at}/references", json=again).json()["type"] == "already_there"


@database
def test_each_objective_shows_what_its_literature_lacks(shelf: Shelf) -> None:
    aim = {"kind": "objective", "content": "To count wells.", "details": {"scope": "specific"}}
    objective = shelf.client.post(f"{shelf.at}/research", json=aim).json()["id"]
    body = {"details": REAL, "objective_ids": [objective]}
    assert shelf.client.post(f"{shelf.at}/references", json=body).status_code == 201
    [row] = shelf.client.get(f"{shelf.at}/references").json()["coverage"]
    assert (row["sources"], row["tanzanian"], row["regional"], row["worldwide"]) == (1, 1, 0, 0)


@database
def test_a_search_names_who_did_not_answer(shelf: Shelf, monkeypatch: pytest.MonkeyPatch) -> None:
    knows(monkeypatch, crossref=DOWN)
    found = shelf.client.post(f"{shelf.at}/references/search", json={"about": "deep learning"})
    assert found.status_code == 200, found.text
    assert found.json()["works"]
    assert [m["supplier"] for m in found.json()["missing"]] == ["crossref"]
    assert shelf.client.get(f"{shelf.at}/references").json()["items"] == [], "Nothing is saved"


@database
def test_nobody_else_opens_the_library(shelf: Shelf, researcher: Researcher) -> None:
    kept = shelf.add()
    stranger = researcher(f"other-{uuid4().hex[:8]}@example.com")
    assert stranger.get(f"{shelf.at}/references").status_code == 404
    own = project(stranger).removesuffix("/files")
    assert stranger.get(f"{own}/references/{kept['id']}").status_code == 404
    assert stranger.delete(f"{own}/references/{kept['id']}").status_code == 404
    assert shelf.client.delete(f"{shelf.at}/references/{kept['id']}").status_code == 204
    assert shelf.client.get(f"{shelf.at}/references").json()["items"] == []


@database
@pytest.mark.parametrize("whole", [False, True])
def test_an_old_answer_is_never_shown_as_the_last_word(shelf: Shelf, whole: bool) -> None:
    id = shelf.add()["id"]

    def begin(n: int) -> None:
        match = {"If-Match": str(shelf.show(id)["row_version"])}
        body: dict[str, Any] = {"details": REAL | {"year": 1900 + n}, "objective_ids": []}
        done = shelf.client.put(f"{shelf.at}/references/{id}", json=body, headers=match)
        assert (done.status_code, done.json()["verification"]) == (200, "unverified"), done.text

    def look() -> dict[str, Any]:
        if not whole:
            return shelf.show(id)
        return shelf.client.get(f"{shelf.at}/references").json()["items"][0]

    seen = while_it_finishes(shelf.post, begin, look)
    assert len(seen) > 3
    for one in seen:
        assert one["checking"] == "checking" or one["verification"] == "different", one
