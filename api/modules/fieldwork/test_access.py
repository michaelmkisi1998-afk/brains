"""Who may do what: researchers, phones, and everything that can stop either."""

from copy import deepcopy
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from conftest import Boss, Browser, Researcher
from main import app
from modules.fieldwork.field_for_tests import (
    HOUSE,
    JPEG,
    SYNC,
    Camp,
    Handset,
    handset,
    join,
    sha,
    upload,
)
from modules.fieldwork.field_for_tests import camp as camp
from modules.fieldwork.field_for_tests import tries as tries
from test_routes import PUBLIC, routes

pytestmark = pytest.mark.database
Json = dict[str, Any]
BAHI: Json = {"village": "Bahi"}


def test_a_phone_token_opens_sync_and_nothing_else(camp: Camp) -> None:
    phone = camp.phone(camp.operator())
    token = phone.client.headers["authorization"].split()[1]
    # As the phone sends it, and as a stolen one could be tried: in the cookie of a browser.
    ways = [
        TestClient(
            app, headers={"origin": "http://localhost:3000", "authorization": f"Bearer {token}"}
        ),
        TestClient(app, headers={"origin": "http://localhost:3000"}, cookies={"brains": token}),
    ]
    tried = 0
    for route in routes():
        if route.path in PUBLIC or route.path.startswith(SYNC):
            continue
        address = route.path.replace("{project_id}", str(camp.project))
        for method in route.methods or ():
            for client in ways:
                refused = client.request(method, address, json={})
                assert refused.status_code in (401, 404, 422), (method, address)
                assert refused.status_code != 422 or route.body_field, (method, address)
                tried += 1
    assert tried > 200
    look = ways[0].get(f"/api/look{camp.at}/records")
    assert look.status_code == 401


def test_only_a_phone_token_opens_sync(camp: Camp, browser: Browser) -> None:
    phone = camp.phone(camp.operator())
    session = camp.client.cookies["brains"]
    ways = [
        camp.client,
        browser(),
        TestClient(app, headers={"authorization": f"Bearer {session}"}),
        TestClient(app, headers={"authorization": "Bearer "}),
        TestClient(app, headers={"authorization": phone.client.headers["authorization"][7:]}),
    ]
    tried = 0
    for route in routes():
        if not route.path.startswith(SYNC) or route.path in PUBLIC:
            continue
        for method in route.methods or ():
            for client in ways:
                refused = client.request(method, route.path, json={})
                assert refused.status_code == 401, (method, route.path)
                tried += 1
    assert tried >= 30


def test_another_researcher_gets_nowhere(camp: Camp, researcher: Researcher) -> None:
    id = camp.operator()
    phone = camp.phone(id)
    record = phone.record(BAHI | {"picture": sha(JPEG)})
    phone.send(record)
    media = camp.get(f"records/{record['id']}")["media"][0]["id"]
    [device] = camp.get(f"operators/{id}/phones")["items"]
    juma = researcher(f"juma-{uuid4().hex[:8]}@example.com")
    body = {"title": "Maize", "starting_point": "topic"}
    own = f"/api/v1/projects/{juma.post('/api/v1/projects', json=body).json()['id']}"
    form = camp.titles["House"]
    ways: list[tuple[str, str, Json | None]] = [
        ("GET", f"operators/{id}", None),
        ("PUT", f"operators/{id}", {"name": "Mine"}),
        ("POST", f"operators/{id}/code", None),
        ("POST", f"operators/{id}/stand-down", None),
        ("POST", f"operators/{id}/bring-back", None),
        ("GET", f"operators/{id}/phones", None),
        ("POST", f"operators/{id}/phones/{device['id']}/cut-off", None),
        ("POST", f"operators/{id}/forms", {"instrument_id": form, "number": 1}),
        ("POST", f"operators/{id}/forms/{form}/take-back", None),
        ("GET", f"records/{record['id']}", None),
        ("GET", f"records/{record['id']}/media/{media}/download", None),
        ("POST", f"records/{record['id']}/identity", None),
        ("POST", f"records/{record['id']}/review", {"decision": "accepted", "reason": "x"}),
        (
            "POST",
            f"records/{record['id']}/choose",
            {"keep": record["id"], "seen": [record["id"]], "reason": "x"},
        ),
    ]
    for method, way, sent in ways:
        for at in (camp.at, own):  # Through her study, and with her IDs in his own.
            assert juma.request(method, f"{at}/{way}", json=sent).status_code == 404, way
    for way in ("operators", "records", "records/counts"):
        assert juma.get(f"{camp.at}/{way}").status_code == 404
        assert juma.get(f"{own}/{way}").json()["items"] == []
    assert juma.get(f"{camp.at}/records/days").status_code == 404
    theirs = juma.get(f"{own}/records/days", params={"form": form, "operator": id}).json()["items"]
    assert sum(d["received"] for d in theirs) == 0
    assert phone.me().json()["state"] == "active"


def test_two_phones_of_one_study_do_not_mix(camp: Camp) -> None:
    juma, asha = camp.phone(camp.operator("Juma")), camp.phone(camp.operator("Asha"))
    record = juma.record(BAHI)
    juma.send(record)
    changed = asha.record({"village": "Other"}, id=record["id"])
    assert asha.send(changed)[0]["status"] == "conflict", "Nothing of the first one is replaced"
    assert camp.get(f"records/{record['id']}")["answers"] == BAHI


@pytest.mark.parametrize("how", ["the operator", "one phone"])
def test_who_was_stopped_may_send_for_14_days(camp: Camp, how: str) -> None:
    id = camp.operator()
    phone = camp.phone(id)
    records = [phone.record(BAHI) for _ in range(3)]
    phone.send(records[0])
    [device] = camp.get(f"operators/{id}/phones")["items"]
    if how == "the operator":
        camp.do(f"operators/{id}/stand-down")
        stopped = ("enumerators", id)
    else:
        camp.do(f"operators/{id}/phones/{device['id']}/cut-off")
        stopped = ("devices", device["id"])

    camp.days_ago(*stopped, 13)
    me = phone.me().json()
    assert (me["state"], [f["open"] for f in me["forms"]]) == ("stopped", [False, False])
    assert me["send_until"]
    refused = phone.client.get(f"{SYNC}/forms/{phone.forms['House']}")
    assert (refused.status_code, refused.json()["type"]) == (403, "stopped")
    [answer] = phone.send(records[1])
    assert (answer["status"], answer["marked"]) == ("accepted", True)
    late = camp.get(f"records/{records[1]['id']}")
    assert (late["late"], late["state"]) == (True, "review")
    assert camp.get(f"records/{records[0]['id']}")["late"] is False

    camp.days_ago(*stopped, 15)
    for refused in (phone.post(records[2]), phone.ask(records[1], "picture", JPEG)):
        assert (refused.status_code, refused.json()["type"]) == (403, "too_late")
    assert phone.me().status_code == 200, "It can still learn why"
    assert camp.count("submissions") == 2
    if how == "the operator":
        camp.do(f"operators/{id}/bring-back")
        assert phone.send(records[2])[0] | {"marked": False} == phone.send(records[2])[0] | {
            "status": "accepted"
        }
        assert camp.get(f"records/{records[2]['id']}")["late"] is False


def test_photos_of_a_late_record_arrive_too(
    camp: Camp, bucket: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    from core import files

    monkeypatch.setattr(files, "check_file", lambda data, type: None)  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    phone = camp.phone(id := camp.operator())
    record = phone.record(BAHI | {"picture": sha(JPEG)})
    camp.do(f"operators/{id}/stand-down")
    camp.days_ago("enumerators", id, 13)
    phone.send(record)
    upload(phone.ask(record, "picture", JPEG), JPEG)
    phone.confirm(record, "picture", JPEG)
    camp.post.deliver()
    assert phone.standing(record)["complete"]


def held(phone: Handset, record: Json) -> set[tuple[int, str]]:
    name = {k: record[k] for k in ("id", "sha256")}
    answers = [
        phone.me(),
        phone.post(record),
        phone.client.get(f"{SYNC}/forms/{phone.forms['House']}"),
        phone.client.post(f"{SYNC}/records/standing", json={"records": [name]}),
        phone.ask(record, "picture", JPEG),
        phone.confirm(record, "picture", JPEG),
    ]
    return {(a.status_code, a.json().get("type", "")) for a in answers}


def test_a_banned_operator_waits_and_sends_after_the_undo(camp: Camp, boss: Boss) -> None:
    id, other = camp.operator("Juma"), camp.phone(camp.operator("Asha"))
    phone = camp.phone(id)
    code = camp.code(id)
    record = phone.record(BAHI)
    user = camp.user_of(id)
    assert boss.do(user, "ban", reason="Invented records").json()["status"] == "banned"
    assert held(phone, record) == {(403, "banned")}
    assert join(code).status_code == 410
    assert other.me().status_code == 200
    assert camp.count("submissions") == 0
    assert boss.do(user, "sign-out").json()["type"] == "operator", "It would do nothing"
    assert boss.do(user, "undo-ban").json()["status"] == "active"
    [answer] = phone.send(record)
    assert (answer["status"], answer["marked"]) == ("accepted", False)


def test_a_ban_is_stronger_than_the_14_days(camp: Camp, boss: Boss) -> None:
    phone = camp.phone(id := camp.operator())
    record = phone.record(BAHI)
    camp.do(f"operators/{id}/stand-down")
    boss.do(camp.user_of(id), "ban", reason="Invented records")
    assert held(phone, record) == {(403, "banned")}


def test_a_banned_researcher_pauses_every_phone_until_the_undo(camp: Camp, boss: Boss) -> None:
    phone = camp.phone(id := camp.operator())
    code = camp.code(id)
    record = phone.record(BAHI)
    researcher = camp.client.get("/api/v1/me").json()["id"]
    assert boss.do(researcher, "ban", reason="Copied a thesis").json()["status"] == "banned"
    assert held(phone, record) == {(403, "paused")}
    assert join(code).json()["type"] == "paused"
    boss.do(researcher, "undo-ban")
    assert phone.send(record)[0]["status"] == "accepted"
    assert join(code).status_code == 200, "The code was not used up"


def test_a_removed_researcher_pauses_it_too(camp: Camp, boss: Boss) -> None:
    phone = camp.phone(camp.operator())
    researcher = camp.client.get("/api/v1/me").json()
    boss.do(researcher["id"], "remove", full_name=researcher["full_name"], reason="Asked for it")
    assert held(phone, phone.record(BAHI)) == {(403, "paused")}


def test_maintenance_never_stops_a_record(
    camp: Camp, bucket: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    phone = camp.phone(id := camp.operator())
    code = camp.code(id)
    record = phone.record(BAHI | {"picture": sha(JPEG)})
    camp.run(
        "INSERT INTO app_settings (id, name, value) VALUES (uuidv7(), 'maintenance', "
        "'\"Back at noon\"') ON CONFLICT (name) DO UPDATE SET value = excluded.value"
    )
    assert camp.client.get(f"{camp.at}/records").status_code == 503
    assert phone.send(record)[0]["status"] == "accepted"
    upload(phone.ask(record, "picture", JPEG), JPEG)
    assert phone.confirm(record, "picture", JPEG).json()["state"] == "checking"
    assert phone.standing(record)["saved"]
    assert phone.me().json()["maintenance"] == "Back at noon"
    for wait in (phone.client.get(f"{SYNC}/forms/{phone.forms['House']}"), join(code)):
        assert (wait.status_code, wait.json()["type"]) == (503, "maintenance")
        assert wait.headers["retry-after"] == "300"
    camp.run("DELETE FROM app_settings WHERE name = 'maintenance'")
    assert join(code).status_code == 200


def test_the_owner_looks_but_never_sees_who_a_person_is(camp: Camp, boss: Boss) -> None:
    id = camp.operator()
    phone = camp.phone(id)
    answers = BAHI | {"head": "Neema Mfano", "picture": sha(JPEG), "voice": sha(b"voice")}
    record = phone.record(answers | {"odd": "Zuhura"})
    phone.send(record)
    camp.do(f"records/{record['id']}/review", {"decision": "accepted", "reason": "Fine"})
    look = f"/api/look{camp.at}"
    ways = ["operators", f"operators/{id}", "records", "records/counts", "records/days"]
    ways.append(f"records/{record['id']}")
    said = ""
    for way in ways:
        seen = boss.client.get(f"{look}/{way}")
        assert seen.status_code == 200, (way, seen.text)
        said += seen.text
    assert "Neema" not in said
    assert "Zuhura" not in said
    shown = boss.client.get(f"{look}/records/{record['id']}").json()
    assert [m["question_key"] for m in shown["media"]] == ["picture"]
    voice = next(m for m in camp.get(f"records/{record['id']}")["media"] if m["identifying"])
    hidden = f"{look}/records/{record['id']}/media/{voice['id']}/download"
    assert boss.client.get(hidden).status_code == 404
    assert boss.client.get(f"{look}/operators/{id}/phones").status_code == 404
    for way in (f"records/{record['id']}/identity", f"operators/{id}/code"):
        assert boss.client.post(f"{look}/{way}").status_code in (404, 405)


def test_what_a_later_version_marks_is_closed_to_the_owners_look_in_old_records(
    camp: Camp, boss: Boss
) -> None:
    phone = camp.phone(camp.operator())
    people = [{"called": "Neema", "age": 34}]
    record = phone.record(BAHI | {"picture": sha(JPEG), "people": people})
    phone.send(record)
    upload(phone.ask(record, "picture", JPEG), JPEG)
    look = f"/api/look{camp.at}/records/{record['id']}"
    [photo] = boss.client.get(look).json()["media"]
    later = deepcopy(HOUSE)
    for question in later["sections"][0]["questions"]:
        question["identifier"] = question["key"] in ("village", "head", "picture", "voice")
        for child in question.get("questions", ()):
            child["identifier"] = True
    camp.publish("House", later)
    seen = boss.client.get(look).json()
    assert (seen["answers"], seen["media"]) == ({"people": [{}]}, [])
    assert seen["closed"] == ["age", "called", "head", "picture", "village", "voice"]
    assert boss.client.get(f"{look}/media/{photo['id']}/download").status_code == 404
    mine = camp.get(f"records/{record['id']}")
    assert (mine["answers"]["village"], mine["closed"]) == ("Bahi", [])
    assert mine["answers"]["people"] == [{"age": 34}]


def test_the_study_of_another_researcher_stays_apart_on_one_phone(
    camp: Camp, researcher: Researcher
) -> None:
    """A phone can hold several operators. Each token shows its own study only."""
    client = researcher(f"maize-{uuid4().hex[:8]}@example.com")
    body = {"title": "Maize", "starting_point": "topic"}
    at = f"/api/v1/projects/{client.post('/api/v1/projects', json=body).json()['id']}"
    other = Camp(client, at, camp.owner, camp.post)
    other.publish("House", HOUSE)
    codes = camp.code(camp.operator()), other.code(other.operator())
    phones = [handset(join(code).json()["token"]) for code in codes]
    assert [p.me().json()["study"] for p in phones] == ["Water", "Maize"]
    assert phones[0].client.get(f"{SYNC}/forms/{phones[1].forms['House']}").status_code == 404
    assert phones[0].send(phones[1].record(BAHI))[0]["reason"] == "unknown_form"
