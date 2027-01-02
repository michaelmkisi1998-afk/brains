"""Operators, their codes, their phones and their forms."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from functools import partial
from uuid import uuid4

import pytest

from core.settings import settings
from modules.fieldwork.field_for_tests import HOUSE, SECRET, SYNC, Camp, handset, join
from modules.fieldwork.field_for_tests import camp as camp
from modules.fieldwork.field_for_tests import tries as tries
from modules.fieldwork.limits import CODE_LETTERS, WRONG_CODES_AN_HOUR
from modules.instruments.service import checksum

pytestmark = pytest.mark.database


def test_an_operator_is_added_renamed_and_joins(camp: Camp) -> None:
    made = camp.do("operators", {"name": "  Juma Bakari "})
    assert (made["name"], made["state"], made["forms"]) == ("Juma Bakari", "waiting", [])
    given = camp.give(made["id"], "House", target=30)
    [form] = given["forms"]
    assert (form["title"], form["number"], form["target"], form["open"]) == ("House", 1, 30, True)
    phone = camp.phone(made["id"])
    me = phone.me().json()
    assert (me["operator_name"], me["study"], me["state"]) == ("Juma Bakari", "Water", "active")
    [shown] = camp.do(f"operators/{made['id']}", {"name": "Juma B."}, "PUT")["forms"]
    assert shown["number"] == 1
    [line] = camp.get("operators")["items"]
    assert (line["name"], line["state"], line["last_sent_at"]) == ("Juma B.", "active", None)
    [phone_line] = camp.get(f"operators/{made['id']}/phones")["items"]
    assert (phone_line["platform"], phone_line["cut_off_at"]) == ("android", None)


def test_adding_the_same_operator_twice_makes_one(camp: Camp) -> None:
    key = {"Idempotency-Key": "once"}
    ids = {
        camp.client.post(f"{camp.at}/operators", json={"name": "Juma"}, headers=key).json()["id"]
        for _ in range(2)
    }
    assert len(ids) == 1
    assert camp.count("enumerators") == 1


def test_a_code_is_easy_to_read_and_never_kept(camp: Camp) -> None:
    id = camp.operator()
    code = camp.code(id)
    plain = code.replace("-", "")
    assert len(plain) == 10
    assert set(plain) <= set(CODE_LETTERS)
    assert not set("0O1IL") & set(CODE_LETTERS)
    rows = str(camp.run("SELECT * FROM one_time_tokens"))
    rows += str(camp.run("SELECT * FROM audit_events WHERE project_id = :p"))
    assert plain not in rows
    assert code not in rows
    # Typed as people type, with small letters and spaces.
    typed = f" {plain[:3].lower()} {plain[3:]}"
    assert join(typed).status_code == 200


def test_a_lost_answer_to_joining_can_be_asked_for_again(camp: Camp) -> None:
    id = camp.operator()
    code = camp.code(id)
    first, again = join(code), join(code)
    assert (first.status_code, again.status_code) == (200, 200)
    assert first.json() == again.json(), "The same token, so whichever arrives is good"
    assert len(camp.get(f"operators/{id}/phones")["items"]) == 1
    # Also when the 7 days end before the phone has a network again.
    camp.run(
        "UPDATE one_time_tokens SET expires_at = now() - interval '1 day' WHERE purpose = "
        "'join_phone'"
    )
    assert join(code).json() == first.json()
    assert handset(first.json()["token"]).me().status_code == 200


def test_a_code_works_for_one_phone_even_if_two_ask_at_once(camp: Camp) -> None:
    code = camp.code(camp.operator())
    with ThreadPoolExecutor(6) as pool:
        secrets = [SECRET] * 3 + [uuid4().hex * 2 for _ in range(3)]
        done = list(zip(secrets, pool.map(partial(join, code), secrets), strict=True))
    good = {secret for secret, answer in done if answer.status_code == 200}
    assert len(good) == 1
    assert len({a.json()["token"] for _, a in done if a.status_code == 200}) == 1
    assert {a.status_code for _, a in done} <= {200, 410}
    assert (
        len(
            camp.run(
                "SELECT 1 FROM devices JOIN enumerators e USING (user_id) WHERE e.project_id = :p"
            )
        )
        == 1
    )


def test_a_phone_that_joins_and_sends_never_blocks_the_researcher(camp: Camp) -> None:
    """Each of them locks the operator, the account and the code. In another order, two could wait
    for each other for ever."""
    id = camp.operator()
    phone = camp.phone(id)
    body = {"name": "Juma B."}
    at = f"{camp.at}/operators/{id}"
    for _ in range(4):
        code = camp.code(id)
        with ThreadPoolExecutor(5) as pool:
            waiting = [
                pool.submit(join, code),
                pool.submit(camp.client.put, at, json=body),
                pool.submit(camp.client.post, f"{at}/code"),
                pool.submit(phone.post, *[phone.record({"village": "Bahi"}) for _ in range(5)]),
                pool.submit(camp.client.post, f"{at}/bring-back"),
            ]
        found = [w.result().status_code for w in waiting]
        assert found[0] in (200, 410)
        assert found[1:] == [200, 201, 200, 200]


def test_wrong_used_old_and_replaced_codes_get_the_same_answer(camp: Camp) -> None:
    used, old, replaced, down = (camp.operator(n) for n in ("A", "B", "C", "D"))
    codes = [camp.code(id) for id in (used, old, replaced, down)]
    assert join(codes[0]).status_code == 200
    camp.run(
        "UPDATE one_time_tokens SET expires_at = now() - interval '1 second' WHERE user_id = :u",
        u=camp.user_of(old),
    )
    camp.code(replaced)
    camp.do(f"operators/{down}/stand-down")
    other = uuid4().hex * 2
    answers = [join(code, other) for code in ("ABCDE-FGHJK", *codes)]
    assert {a.status_code for a in answers} == {410}
    bodies = [{k: v for k, v in a.json().items() if k != "request_id"} for a in answers]
    assert all(b == bodies[0] for b in bodies)


def test_wrong_codes_are_counted_and_right_ones_are_not(camp: Camp, tries: dict[str, int]) -> None:
    code = camp.code(camp.operator())
    for _ in range(3):
        join(code)
    assert [n for name, n in tries.items() if name.startswith("join:")] == [0]
    for _ in range(WRONG_CODES_AN_HOUR):
        assert join("WRONG").status_code == 410
    refused = join(camp.code(camp.operator("Asha")))
    assert (refused.status_code, refused.headers["retry-after"]) == (429, "3600")


def test_a_new_phone_needs_a_new_code_and_the_old_one_goes_on(camp: Camp) -> None:
    id = camp.operator()
    old, new = camp.phone(id), camp.phone(id)
    phones = camp.get(f"operators/{id}/phones")["items"]
    assert len(phones) == 2
    camp.do(f"operators/{id}/phones/{phones[1]['id']}/cut-off")
    assert old.me().json()["state"] == "stopped"
    assert new.me().json()["state"] == "active"


def test_a_phone_of_another_operator_cannot_be_cut_off_through_this_one(camp: Camp) -> None:
    juma, asha = camp.operator("Juma"), camp.operator("Asha")
    camp.phone(asha)
    [phone] = camp.get(f"operators/{asha}/phones")["items"]
    done = camp.client.post(f"{camp.at}/operators/{juma}/phones/{phone['id']}/cut-off")
    assert done.status_code == 404


def test_standing_down_twice_does_not_start_the_14_days_again(camp: Camp) -> None:
    id = camp.operator()
    first = camp.do(f"operators/{id}/stand-down")
    assert first["state"] == "stood_down"
    camp.days_ago("enumerators", id, 5)
    again = camp.do(f"operators/{id}/stand-down")
    assert again["stood_down_at"] < first["stood_down_at"]
    for way, body in (
        ("code", None),
        ("forms", {"instrument_id": camp.titles["House"], "number": 1}),
    ):
        refused = camp.client.post(f"{camp.at}/operators/{id}/{way}", json=body)
        assert (refused.status_code, refused.json()["type"]) == (409, "stood_down")
    assert camp.do(f"operators/{id}/bring-back")["state"] in ("waiting", "active")
    assert camp.code(id)


def test_the_phone_gets_whole_forms_that_match_their_checksum(camp: Camp) -> None:
    phone = camp.phone(camp.operator("Juma", "House"))
    [form] = phone.me().json()["forms"]
    shown = phone.client.get(f"{SYNC}/forms/{form['id']}").json()
    assert shown["definition"]["sections"][0]["questions"][0]["key"] == "village"
    assert checksum(shown["definition"]).hex() == shown["checksum"] == form["checksum"]
    assert phone.client.get(f"{SYNC}/forms/{uuid4()}").status_code == 404


def test_an_operator_sees_only_forms_that_were_given(camp: Camp) -> None:
    juma, asha = camp.phone(camp.operator("Juma", "House")), camp.phone(camp.operator("Asha"))
    other = asha.forms["Patients"]
    assert set(juma.forms) == {"House"}
    assert juma.client.get(f"{SYNC}/forms/{other}").status_code == 404


def test_a_new_version_takes_the_place_of_the_old_one(camp: Camp) -> None:
    id = camp.operator("Juma", "House")
    phone = camp.phone(id)
    assert camp.publish("House", HOUSE) == 2
    camp.give(id, "House", 2)
    forms = {f["number"]: f["open"] for f in phone.me().json()["forms"]}
    assert forms == {1: False, 2: True}
    old = phone.client.get(f"{SYNC}/forms/{phone.forms['House']}")
    assert old.status_code == 200, "Its words are needed for a record that is still on the phone"
    camp.give(id, "House", 1)
    assert {f["number"]: f["open"] for f in phone.me().json()["forms"]} == {1: True, 2: False}


def test_a_form_is_taken_back_or_put_away(camp: Camp) -> None:
    id = camp.operator()
    phone = camp.phone(id)
    camp.do(f"operators/{id}/forms/{camp.titles['House']}/take-back")
    camp.do(f"operators/{id}/forms/{camp.titles['House']}/take-back")
    camp.do(f"instruments/{camp.titles['Patients']}/archive")
    assert [f["open"] for f in phone.me().json()["forms"]] == [False, False]
    body = {"instrument_id": camp.titles["Patients"], "number": 1}
    refused = camp.client.post(f"{camp.at}/operators/{id}/forms", json=body)
    assert refused.json()["type"] == "form_archived"
    body["number"] = 2
    assert camp.client.post(f"{camp.at}/operators/{id}/forms", json=body).status_code == 404


def test_a_draft_cannot_be_given(camp: Camp) -> None:
    made = camp.do("instruments", {"kind": "questionnaire", "title": "Draft"})
    body = {"instrument_id": made["id"], "number": 1}
    refused = camp.client.post(f"{camp.at}/operators/{camp.operator()}/forms", json=body)
    assert refused.json()["type"] == "form_not_found"


def test_a_token_lasts_as_long_as_the_phone_is_used(camp: Camp) -> None:
    phone = camp.phone(id := camp.operator())
    user = camp.user_of(id)
    camp.run("UPDATE sessions SET expires_at = now() + interval '1 day' WHERE user_id = :u", u=user)
    camp.run(
        "UPDATE devices SET last_seen_at = now() - interval '1 hour' WHERE user_id = :u", u=user
    )
    assert phone.me().status_code == 200
    [(left,)] = camp.run("SELECT expires_at - now() FROM sessions WHERE user_id = :u", u=user)
    assert left > timedelta(days=399)
    camp.run("UPDATE sessions SET expires_at = now() WHERE user_id = :u", u=user)
    assert phone.me().json()["type"] == "phone_unknown"


def test_the_phone_needs_no_origin_but_a_browser_still_does(camp: Camp) -> None:
    assert "origin" not in camp.phone(camp.operator()).client.headers
    origin = {"origin": "https://elsewhere.example.com"}
    refused = camp.client.post(f"{camp.at}/operators", json={"name": "X"}, headers=origin)
    assert refused.json()["type"] == "wrong_origin"
    assert settings().web_address != origin["origin"]
