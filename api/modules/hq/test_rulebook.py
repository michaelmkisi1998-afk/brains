"""Adding a school, preparing its rules, and publishing them."""

from datetime import date, timedelta
from typing import Any

import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import DBAPIError

from conftest import APP_SERVER, NAME, Boss, Researcher
from core.database import new_id

pytestmark = pytest.mark.database
HQ = "/api/v1/hq"


def rule(key: str, value: Any, applies_to: str = "all", **other: Any) -> dict[str, Any]:
    proof = {
        "source_url": "https://example.ac.tz/guide.pdf",
        "source_page": "page 9",
        "source_words": "Made up for this test.",
        "document_year": 2025,
        "checked_on": "2026-12-30",
    }
    return {"key": key, "value": value, "applies_to": applies_to} | proof | other


def school(boss: Boss) -> tuple[str, str]:
    short = f"T{new_id().hex[-8:]}"
    body = {"name": f"Test University {short}", "short_name": short}
    made = boss.client.post(f"{HQ}/schools", json=body)
    assert made.status_code == 201, made.text
    return made.json()["school"]["id"], short


def save(boss: Boss, whose: str, rules: list[dict[str, Any]], seen: str | None = None) -> Any:
    got = boss.client.put(f"{HQ}/rules/{whose}/draft", json={"rules": rules, "replaces": seen})
    assert got.status_code == 200, got.text
    return got.json()["draft"]


def publish(boss: Boss, whose: str, draft: str) -> Any:
    body = {"draft_id": draft, "code": boss.code()}
    return boss.client.post(f"{HQ}/rules/{whose}/publish", json=body)


def test_a_new_school_reaches_researchers_only_when_published(
    boss: Boss, researcher: Researcher
) -> None:
    person = researcher(f"rulebook-{new_id().hex}@example.com")
    id, short = school(boss)

    def listed() -> bool:
        return short in {s["short_name"] for s in person.get("/api/v1/schools").json()["items"]}

    body = {"title": "Maji", "starting_point": "topic"}
    at = f"/api/v1/projects/{person.post('/api/v1/projects', json=body).json()['id']}/rules"
    draft = save(boss, id, [rule("line_spacing", 2)])
    assert listed() is False
    assert person.put(f"{at}/school", json={"school_id": id}).status_code == 404

    first = publish(boss, id, draft["id"])
    assert first.status_code == 200, first.text
    assert (first.json()["draft"], len(first.json()["versions"])) == (None, 1)
    assert listed() is True
    shown = person.put(f"{at}/school", json={"school_id": id}).json()
    assert next(r["value"] for r in shown["rules"] if r["key"] == "line_spacing") == 2

    # The next version is prepared, then published. The project notices only the second.
    draft = save(boss, id, [rule("line_spacing", 2.5), rule("most_pages", 90, "masters")])
    changes: list[Any] = draft["changes"]
    assert [(c["key"], c["old"] and c["old"]["value"], c["new"]["value"]) for c in changes] == [
        ("line_spacing", 2, 2.5),
        ("most_pages", None, 90),
    ]
    assert boss.client.get(f"{HQ}/rules/{id}").json()["projects"] == 1
    assert person.get(at).json()["newer_rules"] is False
    second = publish(boss, id, draft["id"]).json()
    assert second["version"] == second["versions"][1]["version"] + ".02"
    now = person.get(at).json()
    assert now["newer_rules"] is True
    assert next(r["value"] for r in now["rules"] if r["key"] == "line_spacing") == 2
    accepted = person.post(f"{at}/accept-newer").json()
    assert next(r["value"] for r in accepted["rules"] if r["key"] == "line_spacing") == 2.5

    old = boss.client.get(f"{HQ}/rule-versions/{second['versions'][1]['id']}").json()["rules"]
    assert [(r["key"], r["value"]) for r in old] == [("line_spacing", 2)]


def test_rules_without_proof_are_not_published(boss: Boss) -> None:
    id, _ = school(boss)
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    rules = [
        rule("justify", False, source_url=None, source_words=None),
        rule("line_spacing", 2, checked_on=tomorrow),
    ]
    draft = save(boss, id, rules)
    assert draft["faults"] == [
        "line_spacing (all): the day it was checked is in the future.",
        "justify (all): add the link, the exact words.",
    ]
    refused = publish(boss, id, draft["id"])
    assert (refused.status_code, refused.json()["type"]) == (422, "not_ready")

    for wrong in (
        [rule("line_spacing", 9)],
        [rule("justify", True), rule("justify", False)],
        [rule("justify", True, source_url="javascript:alert(1)")],
        [rule("justify", True, "everyone")],
    ):
        body = {"rules": wrong, "replaces": draft["id"]}
        assert boss.client.put(f"{HQ}/rules/{id}/draft", json=body).status_code == 422, wrong


def test_a_common_rule_cannot_be_removed(boss: Boss) -> None:
    common: Any = boss.client.get(f"{HQ}/rules/common").json()
    assert len(common["rules"]) == 22
    fewer = [r for r in common["rules"] if r["key"] != "mark_sheet"]
    draft = save(boss, "common", fewer, common["draft"] and common["draft"]["id"])
    assert draft["faults"] == ["mark_sheet (all): a common rule can change but not be removed."]
    assert publish(boss, "common", draft["id"]).json()["type"] == "not_ready"
    same = save(boss, "common", common["rules"], draft["id"])
    assert same["faults"] == ["Nothing is different from the rules in use."]
    gone = boss.client.delete(f"{HQ}/rules/common/draft/{same['id']}")
    assert (gone.status_code, gone.json()["draft"]) == (200, None)


def test_two_admins_do_not_overwrite_each_other(boss: Boss) -> None:
    id, short = school(boss)
    first = save(boss, id, [rule("justify", False)])["id"]
    second = save(boss, id, [rule("justify", True)], first)["id"]
    late: Any = {"rules": [], "replaces": first}
    got = boss.client.put(f"{HQ}/rules/{id}/draft", json=late)
    assert (got.status_code, got.json()["type"]) == (409, "draft_changed")
    assert publish(boss, id, first).json()["type"] == "draft_changed"
    assert boss.client.delete(f"{HQ}/rules/{id}/draft/{first}").status_code == 409
    again = {"name": "Another name", "short_name": short.lower()}
    assert boss.client.post(f"{HQ}/schools", json=again).json()["type"] == "school_exists"
    assert publish(boss, id, second).status_code == 200


def test_an_admin_prepares_and_only_the_owner_publishes(
    boss: Boss, owner: Engine, researcher: Researcher
) -> None:
    helper = Boss(researcher(f"rule-helper-{new_id().hex}@example.com"), owner)
    boss.do(helper.id, "admin", admin=True)
    id, _ = school(helper)
    draft = save(helper, id, [rule("justify", False)])["id"]
    assert publish(helper, id, draft).json()["type"] == "owner_only"
    wrong = {"draft_id": draft, "code": "000000x"}
    got = boss.client.post(f"{HQ}/rules/{id}/publish", json=wrong)
    assert got.json()["type"] == "wrong_code"
    assert publish(boss, id, draft).status_code == 200
    line = boss.client.get(f"{HQ}/logbook", params={"limit": 1}).json()["items"][0]
    assert line["action"] == "hq.rules_published"


def test_the_database_itself_keeps_published_rules_unchanged(boss: Boss) -> None:
    id, _ = school(boss)
    assert publish(boss, id, save(boss, id, [rule("justify", False)])["id"]).status_code == 200
    pack = "(SELECT id FROM rule_packs WHERE institution_id = :s)"
    app = create_engine(f"{APP_SERVER}/{NAME}")
    for change in (
        "UPDATE rule_packs SET version = 'x' WHERE institution_id = :s",
        "UPDATE rule_packs SET status = 'draft', version = 'draft' WHERE institution_id = :s",
        "DELETE FROM rule_packs WHERE institution_id = :s",
        f"DELETE FROM rule_pack_rules WHERE rule_pack_id = {pack}",  # noqa: S608
        f"UPDATE rule_pack_rules SET value = 'true' WHERE rule_pack_id = {pack}",  # noqa: S608
        "INSERT INTO rule_pack_rules (id, rule_pack_id, category, rule_key, value, checked_on) "
        f"SELECT uuidv7(), {pack}, 'viva', 'viva_required', 'true', '2026-12-30'",
    ):
        with pytest.raises(DBAPIError, match=r"cannot change|permission denied"), app.begin() as c:
            c.execute(text(change), {"s": id})
    app.dispose()
