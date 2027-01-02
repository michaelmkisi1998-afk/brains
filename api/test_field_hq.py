"""Operators as HQ sees them: never as ordinary people, and with only what can be true for them."""

from typing import Any

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import ProgrammingError

from conftest import Boss, Researcher
from core.database import engine
from core.settings import settings
from modules.fieldwork.field_for_tests import Camp
from modules.fieldwork.field_for_tests import camp as camp
from modules.fieldwork.field_for_tests import tries as tries

pytestmark = pytest.mark.database
Json = dict[str, Any]
PEOPLE = "/api/v1/hq/people"


def found(client: Any, **asked: str) -> dict[str, Json]:
    done = client.get(PEOPLE, params=asked | {"limit": 100})
    assert done.status_code == 200, done.text
    return {p["id"]: p for p in done.json()["items"]}


def test_the_owner_sees_what_an_operator_is(camp: Camp, boss: Boss) -> None:
    operator = camp.operator("Juma Shamba")
    camp.phone(operator)
    camp.phone(operator)
    user, amina = camp.user_of(operator), camp.client.get("/api/v1/me").json()
    study = {"project_id": str(camp.project), "title": "Water"}
    study |= {"researcher_id": amina["id"], "researcher_name": amina["full_name"]}
    people = found(boss.client)
    assert (people[user]["kind"], people[user]["study"]) == ("operator", study)
    assert (people[amina["id"]]["kind"], people[amina["id"]]["study"]) == ("person", None)
    assert set(found(boss.client, kind="operator", search="Shamba")) == {user}
    assert user not in found(boss.client, kind="person")
    assert boss.client.get(PEOPLE, params={"kind": "robot"}).status_code == 422
    shown = boss.client.get(f"{PEOPLE}/{user}").json()
    assert (shown["kind"], shown["study"]) == ("operator", study)
    assert (shown["open_sessions"], shown["phones"]) == (0, 2), "Phones are not sign-ins"
    looked = camp.run(
        "SELECT count(*) FROM audit_events WHERE action = 'hq.looked' AND target_id = :u", u=user
    )
    assert looked[0][0] == 1


def test_a_list_with_studies_is_in_the_logbook(camp: Camp, boss: Boss) -> None:
    camp.operator("Juma Shamba")
    me = boss.client.get("/api/v1/me").json()["id"]

    def lines() -> int:
        query = "SELECT count(*) FROM audit_events WHERE action = 'hq.looked' AND target_id = :i"
        return camp.run(query, i=me)[0][0]

    found(boss.client, kind="person")
    assert lines() == 0, "No study was shown"
    for _ in range(2):
        found(boss.client, kind="operator")
    assert lines() == 1


def test_a_ban_and_its_undo(camp: Camp, boss: Boss) -> None:
    operator = camp.operator("Juma Shamba")
    phone = camp.phone(operator)
    user = camp.user_of(operator)
    banned = boss.do(user, "ban", reason="Invented records").json()
    assert (banned["status"], banned["study"]["title"], banned["phones"]) == ("banned", "Water", 1)
    assert user in found(boss.client, status="banned")
    assert phone.me().status_code == 403
    assert camp.get(f"operators/{operator}")["state"] == "paused", "The researcher can see why"
    assert boss.do(user, "undo-ban").json()["status"] == "active"
    assert phone.me().status_code == 200


def test_what_would_do_nothing_is_refused(camp: Camp, boss: Boss) -> None:
    operator = camp.operator("Juma Shamba")
    phone, code = camp.phone(operator), camp.code(operator)
    user = camp.user_of(operator)
    ways: list[tuple[str, Json]] = [("sign-out", {}), ("password-reset", {})]
    ways.append(("admin", {"admin": True}))
    for way, body in ways:
        refused = boss.do(user, way, **body)
        assert (refused.status_code, refused.json()["type"]) == (409, "operator"), way
    assert phone.me().status_code == 200
    unused = camp.run("SELECT used_at FROM one_time_tokens WHERE user_id = :u", u=user)
    assert None in [r[0] for r in unused], f"The code {len(code)} still works"
    logged = "SELECT 1 FROM audit_events WHERE action = 'hq.signed_out' AND target_id = :u"
    assert camp.run(logged, u=user) == [], "The Logbook says nothing that did not happen"


def test_an_admin_sees_the_kind_but_not_the_study(
    camp: Camp, boss: Boss, researcher: Researcher
) -> None:
    helper = Boss(researcher("field-helper@example.com"), camp.owner)
    assert boss.do(helper.id, "admin", admin=True).status_code == 200
    assert helper.client.post(
        "/api/v1/auth/two-step/enter", json={"code": helper.code()}
    ).is_success
    user = camp.user_of(camp.operator("Juma Shamba"))
    listed = found(helper.client)[user]
    shown = helper.client.get(f"{PEOPLE}/{user}").json()
    banned = helper.do(user, "ban", reason="Invented records").json()
    for seen in (listed, shown, banned):
        assert (seen["kind"], seen["study"]) == ("operator", None)
        assert "Water" not in str(seen)
    assert helper.do(user, "undo-ban").json()["status"] == "active"
    refused = helper.do(user, "remove", full_name="Juma Shamba", reason="Not mine to do")
    assert (refused.status_code, refused.json()["type"]) == (403, "owner_only")


def test_only_the_owners_look_may_ask_for_the_study(camp: Camp) -> None:
    user = camp.user_of(camp.operator())
    amina = camp.client.get("/api/v1/me").json()["id"]
    ask = text("SELECT user_id, project_id FROM brains_studies_of(:u)")
    with engine().connect() as c, pytest.raises(ProgrammingError, match="permission denied"):
        c.execute(ask, {"u": [user]})
    made = create_engine(settings().view_url.get_secret_value())
    with made.connect() as c:
        rows = c.execute(ask, {"u": [user, amina]}).all()
        assert [(str(r.user_id), r.project_id) for r in rows] == [(user, camp.project)]
    made.dispose()
