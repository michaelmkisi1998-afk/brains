from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError

from conftest import Browser, Post, Researcher
from core.database import transaction
from modules.exports import service as exports
from modules.exports import test_exports
from modules.exports.checks import Check
from modules.exports.test_exports import ask, change, written
from modules.missions.models import Mission
from modules.missions.service import rank_for

pytestmark = [pytest.mark.database, pytest.mark.usefixtures("bucket")]
seen = test_exports.seen
"""The export works without its sandbox."""


@pytest.fixture
def checked(monkeypatch: pytest.MonkeyPatch, seen: test_exports.Seen) -> dict[str, bool]:
    """Whether the page checks of the next files pass."""
    says = {"ok": True}

    def check(*_: object) -> list[Check]:
        return [Check(rule="paper", ok=says["ok"], wanted=[21.0, 29.7], found=[21.0, 29.7])]

    monkeypatch.setattr(exports, "check_pages", check)
    monkeypatch.setattr(exports, "check_length", lambda *_: [])  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    return says


def missing(client: TestClient, document: str) -> str | None:
    """Why it cannot be finished. Asking to finish it must give the same reason."""
    why = client.get(f"{document}/mission").json()["missing"]
    if why:
        refused = client.post(f"{document}/mission")
        assert (refused.status_code, refused.json()["type"]) == (409, f"mission_{why}")
    return why


def rank(client: TestClient) -> dict[str, Any]:
    return client.get("/api/v1/me/service").json()


def test_a_mission_is_finished_only_when_its_checks_pass(
    researcher: Researcher, post: Post, checked: dict[str, bool]
) -> None:
    client = researcher("mission-one@example.com")
    _, document, section = written(client)
    assert rank(client) == {
        "finished": 0,
        "rank": "recruit",
        "next_rank": "scout",
        "next_at": 1,
    }
    assert missing(client, document) == "not_exported"
    ask(client, document)
    assert missing(client, document) == "being_made"
    checked["ok"] = False
    post.deliver()
    assert missing(client, document) == "checks_failed"
    change(client, section, "Water is near.")
    checked["ok"] = True
    ask(client, document)
    post.deliver()
    change(client, section, "Water is far again.")
    assert missing(client, document) == "text_changed"
    ask(client, document)
    post.deliver()
    assert missing(client, document) is None
    assert client.get(f"{document}/mission").json()["finished_at"] is None

    first = client.post(f"{document}/mission").json()
    assert first["finished_at"]
    assert client.post(f"{document}/mission").json() == first, "Asked twice, finished once"
    assert (rank(client)["finished"], rank(client)["rank"]) == (1, "scout")
    change(client, section, "One more line.")
    assert client.get(f"{document}/mission").json()["finished_at"] == first["finished_at"]


def test_each_person_has_only_their_own_missions(
    researcher: Researcher,
    browser: Browser,
    post: Post,
    checked: dict[str, bool],
    owner: Engine,
) -> None:
    amina, juma = researcher("mission-a@example.com"), researcher("mission-j@example.com")
    _, document, _ = written(amina)
    ask(amina, document)
    post.deliver()
    assert amina.post(f"{document}/mission").status_code == 200
    for other, answer in ((juma, 404), (browser(), 401)):
        assert other.get(f"{document}/mission").status_code == answer
        assert other.post(f"{document}/mission").status_code == answer
    assert browser().get("/api/v1/me/service").status_code == 401
    assert rank(juma)["finished"] == 0
    assert rank(amina)["finished"] == 1

    # The database refuses too, whatever the code does.
    project = UUID(document.split("/")[4])
    him = juma.get("/api/v1/me").json()["id"]
    with transaction() as db:
        assert db.query(Mission).count() == 0
    with pytest.raises(DBAPIError), transaction(project=project) as db:
        db.execute(text("UPDATE missions SET confirmed_by = :p"), {"p": him})
    with pytest.raises(DBAPIError), transaction(project=project) as db:
        db.execute(text("DELETE FROM missions"))


@pytest.mark.parametrize(
    ("finished", "held", "after"),
    [
        (0, "recruit", 1),
        (2, "scout", 3),
        (3, "operator", 5),
        (7, "specialist", 8),
        (11, "squad_leader", 12),
        (12, "field_commander", None),
        (40, "field_commander", None),
    ],
)
def test_ranks_come_from_finished_missions(finished: int, held: str, after: int | None) -> None:
    got = rank_for(finished)
    assert (got.rank, got.next_at) == (held, after)
