"""Which rule wins, who may change it, and what happens when a school publishes new ones."""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import DBAPIError

from conftest import APP_SERVER, NAME, OWNER_URL, Researcher
from modules.rule_pack import loader

pytestmark = pytest.mark.database


def _project(client: TestClient, level: str | None = "masters") -> str:
    body = {"title": "Maji", "starting_point": "topic", "qualification_level": level}
    return f"/api/v1/projects/{client.post('/api/v1/projects', json=body).json()['id']}/rules"


def _school(client: TestClient, name: str) -> str:
    items = client.get("/api/v1/schools").json()["items"]
    return next(s["id"] for s in items if s["short_name"] == name)


def _rules(shown: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {r["key"]: r for r in shown["rules"]}


def _values(client: TestClient, at: str, kind: str) -> dict[str, Any]:
    shown = client.get(at, params={"kind": kind}).json()
    return {key: rule["value"] for key, rule in _rules(shown).items()}


def test_every_project_starts_with_the_common_rules(researcher: Researcher) -> None:
    client = researcher("common@example.com")
    shown = client.get(_project(client)).json()
    assert shown["school"] is None
    assert shown["newer_rules"] is False
    assert len(shown["rules"]) == 21
    assert {r["source"] for r in shown["rules"]} == {"common"}
    assert {r["replaces"] for r in shown["rules"]} == {None}
    assert _rules(shown)["most_pages"]["value"] == 20


def test_a_school_replaces_the_common_rules_and_says_so(researcher: Researcher) -> None:
    client = researcher("school@example.com")
    at = _project(client)
    body = {"school_id": _school(client, "SAUT")}
    shown = client.put(f"{at}/school", json=body, params={"kind": "dissertation"}).json()
    assert shown["school"]["short_name"] == "SAUT"
    spacing = _rules(shown)["line_spacing"]
    # By hand, from SAUT's own guide: double spacing, where the common rule is 1.5.
    assert (spacing["value"], spacing["source"]) == (2.0, "school")
    assert spacing["source_url"].startswith("https://")
    assert "PDF page" in spacing["source_page"]
    assert spacing["source_words"]
    assert (spacing["replaces"]["value"], spacing["replaces"]["source"]) == (1.5, "common")
    assert _rules(shown)["most_pages"]["value"] == 110
    # The limit for the whole dissertation must not reach the proposal.
    assert _values(client, at, "proposal")["most_pages"] != 110
    back = client.put(f"{at}/school", json={"school_id": None}).json()
    assert {r["source"] for r in back["rules"]} == {"common"}


def test_a_level_changes_the_rules(researcher: Researcher) -> None:
    client = researcher("level@example.com")
    found: dict[str | None, tuple[Any, ...]] = {}
    for level in ("undergraduate", "diploma", "masters", "independent"):
        at = _project(client, level)
        client.put(f"{at}/school", json={"school_id": _school(client, "TUMA")})
        values = _values(client, at, "dissertation")
        found[level] = values["chapter_layout"], values["abstract_words"]
    assert found == {
        "undergraduate": ("five", 120),
        "diploma": ("five", 120),
        "masters": ("six", 300),
        "independent": ("five", 300),
    }


def test_the_level_can_be_changed_later(researcher: Researcher) -> None:
    client = researcher("level-later@example.com")
    at = _project(client, None)
    client.put(f"{at}/school", json={"school_id": _school(client, "TUMA")})
    query = {"kind": "dissertation"}
    before = _values(client, at, "dissertation")
    shown = client.put(f"{at}/level", json={"level": "masters"}, params=query).json()
    now = {key: rule["value"] for key, rule in _rules(shown).items()}
    # By hand, from TUMA's own rules: six chapters for a master's, five without a level.
    assert (before["chapter_layout"], now["chapter_layout"]) == ("five", "six")
    assert shown["level"] == client.get(at).json()["level"] == "masters"
    assert client.put(f"{at}/level", json={"level": "professor"}).status_code == 422
    assert client.put(f"{at}/level", json={"level": None}, params=query).json()["level"] is None
    assert _values(client, at, "dissertation") == before


def test_the_researchers_own_rule_beats_both(researcher: Researcher) -> None:
    client = researcher("own@example.com")
    at = _project(client)
    client.put(f"{at}/school", json={"school_id": _school(client, "SAUT")})
    body = {"value": 1.15, "reason": "My supervisor asked", "applies_to": "dissertation"}
    query = {"kind": "dissertation"}
    shown = client.put(f"{at}/own/line_spacing", json=body, params=query).json()
    mine = _rules(shown)["line_spacing"]
    assert (mine["value"], mine["source"], mine["reason"]) == (1.15, "own", "My supervisor asked")
    assert mine["replaces"]["source"] == "school"
    assert mine["replaces"]["replaces"]["source"] == "common"
    assert _values(client, at, "proposal")["line_spacing"] != 1.15
    # The one for this kind of work wins over the one for all, and hides it.
    shown = client.put(f"{at}/own/line_spacing", json={"value": 3}, params=query).json()
    assert _rules(shown)["line_spacing"]["value"] == 1.15
    assert _rules(shown)["line_spacing"]["replaces"]["source"] == "school"
    assert _values(client, at, "proposal")["line_spacing"] == 3
    gone = client.delete(f"{at}/own/line_spacing", params=query | {"applies_to": "dissertation"})
    assert _rules(gone.json())["line_spacing"]["value"] == 3
    again = client.delete(f"{at}/own/line_spacing", params={"applies_to": "dissertation"})
    assert again.status_code == 404


@pytest.mark.parametrize(
    ("key", "value", "status"),
    [
        ("margin_left_cm", 35, 422),
        ("margin_left_cm", "4", 422),
        ("margin_left_cm", None, 422),
        ("font", "Comic Sans MS", 422),
        ("justify", 1, 422),
        ("mark_sheet", [{"part": "All", "marks": 99}], 422),
        ("mark_sheet", [], 422),
        ("colour", "red", 404),
        ("model_config", {}, 404),
        ("mark_sheet", [{"part": "a\x00", "marks": 100}], 422),
    ],
)
def test_a_senseless_rule_is_refused(
    researcher: Researcher, key: str, value: Any, status: int
) -> None:
    client = researcher(f"senseless-{abs(hash((key, str(value))))}@example.com")
    at = _project(client)
    assert client.put(f"{at}/own/{key}", json={"value": value}).status_code == status
    noted = {"value": False, "reason": "a\x00"}
    assert client.put(f"{at}/own/justify", json=noted).status_code == 422
    assert "own" not in {r["source"] for r in client.get(at).json()["rules"]}


def test_other_people_are_kept_out(researcher: Researcher, browser: Any) -> None:
    mine, other, nobody = (
        researcher("a-rule@example.com"),
        researcher("b-rule@example.com"),
        browser(),
    )
    at = _project(mine)
    mine.put(f"{at}/own/justify", json={"value": False})
    for client, status in ((other, 404), (nobody, 401)):
        assert client.get(at).status_code == status
        assert client.put(f"{at}/own/justify", json={"value": True}).status_code == status
        assert client.delete(f"{at}/own/justify").status_code == status
        assert client.put(f"{at}/school", json={"school_id": None}).status_code == status
        assert client.post(f"{at}/accept-newer").status_code == status
    assert nobody.get("/api/v1/schools").status_code == 401
    assert _values(mine, at, "proposal")["justify"] is False
    assert _values(other, _project(other), "proposal")["justify"] is True


def test_the_database_keeps_projects_apart_and_rules_unchanged(
    researcher: Researcher, owner: Engine
) -> None:
    client = researcher("rows@example.com")
    first, second = _project(client), _project(client)
    client.put(f"{first}/own/justify", json={"value": False})
    app = create_engine(f"{APP_SERVER}/{NAME}")
    seen = "SELECT count(*) FROM project_rule_overrides"
    enter = "SELECT set_config('app.project_id', :id, true)"
    counts: list[int] = []
    for at in (None, second, first):
        with app.begin() as c:
            if at:
                c.execute(text(enter), {"id": at.split("/")[4]})
            counts.append(c.execute(text(seen)).scalar_one())
    assert counts == [0, 0, 1]
    for table in ("institutions", "rule_packs", "rule_pack_rules"):
        refused = pytest.raises(DBAPIError, match=r"permission denied|cannot change")
        with refused, app.begin() as c:
            c.execute(text(f"DELETE FROM {table}"))  # noqa: S608
    app.dispose()


def _changed(folder: Path, version: str, spacing: float) -> None:
    path = folder / "suza.json"
    pack = json.loads(path.read_text(encoding="utf-8"))
    pack["version"] = version
    rule = {
        **{"key": "line_spacing", "category": "format", "applies_to": "all", "value": spacing},
        **{"source_url": "https://example.com/", "source_page": "PDF page 1"},
        **{"document_year": 2026, "checked_on": "2026-12-28", "words": "For this test only."},
    }
    pack["rules"] = [r for r in pack["rules"] if r["key"] != "line_spacing"] + [rule]
    path.write_text(json.dumps(pack), encoding="utf-8")


def test_a_project_keeps_its_rules_until_it_accepts_newer_ones(
    researcher: Researcher, tmp_path: Path
) -> None:
    client = researcher("newer@example.com")
    old = _project(client)
    client.put(f"{old}/school", json={"school_id": _school(client, "SUZA")})
    assert loader.load(OWNER_URL) == 0, "Loading the same files again adds nothing"

    folder = tmp_path / "packs"
    shutil.copytree(loader.FOLDER, folder)
    _changed(folder, "2099-01-01", 2.5)
    assert loader.load(OWNER_URL, folder) == 1
    shown = client.get(old).json()
    assert shown["newer_rules"] is True
    assert _rules(shown)["line_spacing"]["value"] == 1.5
    fresh = _project(client)
    client.put(f"{fresh}/school", json={"school_id": _school(client, "SUZA")})
    assert _values(client, fresh, "proposal")["line_spacing"] == 2.5

    accepted = client.post(f"{old}/accept-newer").json()
    assert accepted["newer_rules"] is False
    assert _rules(accepted)["line_spacing"]["value"] == 2.5

    _changed(folder, "2099-01-01", 3)
    with pytest.raises(SystemExit, match="still say version"):
        loader.load(OWNER_URL, folder)
    _changed(folder, "2098-01-01", 3)
    with pytest.raises(SystemExit, match="older"):
        loader.load(OWNER_URL, folder)
    assert _values(client, old, "proposal")["line_spacing"] == 2.5
