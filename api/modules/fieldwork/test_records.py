"""What the researcher sees of the records, and decides about them."""

from typing import Any
from uuid import uuid4

import pytest

from modules.fieldwork.field_for_tests import Camp, Handset
from modules.fieldwork.field_for_tests import camp as camp
from modules.fieldwork.field_for_tests import tries as tries

pytestmark = pytest.mark.database
Json = dict[str, Any]


def houses(phone: Handset, count: int) -> list[Json]:
    return [phone.record({"village": f"V{n}", "head": "Neema"}) for n in range(count)]


def page(camp: Camp, **filters: Any) -> Json:
    done = camp.client.get(f"{camp.at}/records", params=filters)
    assert done.status_code == 200, done.text
    return done.json()


def test_the_list_goes_by_pages_and_filters(camp: Camp) -> None:
    ids = {name: camp.operator(name) for name in ("Juma", "Asha")}
    juma, asha = (camp.phone(id) for id in ids.values())
    sent = houses(juma, 5)
    for record in sent:
        juma.send(record)
    patient = asha.record({"study_number": "P1"}, form="Patients")
    fault = asha.record({}, form="House")
    asha.send(patient)
    asha.send(fault)
    newest = [r["id"] for r in (fault, patient, *reversed(sent))]

    seen: list[str] = []
    cursor: str | None = None
    for size in (3, 3, 1):
        found = page(camp, limit=3, **({"cursor": cursor} if cursor else {}))
        assert len(found["items"]) == size
        seen += [r["id"] for r in found["items"]]
        cursor = found["next"]
    assert (seen, cursor) == (newest, None)

    def only(**filters: Any) -> list[str]:
        return [r["id"] for r in page(camp, **filters)["items"]]

    assert only(operator=ids["Asha"]) == newest[:2]
    assert only(form=camp.titles["Patients"]) == [patient["id"]]
    assert only(state="review") == [fault["id"]]
    assert only(form=camp.titles["House"], operator=ids["Asha"], state="new") == []
    assert camp.client.get(f"{camp.at}/records?cursor={uuid4()}").status_code == 404
    assert "answers" not in page(camp)["items"][0]
    assert "Neema" not in str(page(camp))
    assert "Neema" not in str([camp.get(f"records/{id}") for id in newest])


def test_the_counts(camp: Camp) -> None:
    juma, asha = camp.phone(camp.operator("Juma")), camp.phone(camp.operator("Asha"))
    first, *rest = houses(juma, 3)
    juma.send(first, *rest, juma.record({}, consent=False), juma.record({}))
    juma.send(juma.record({"village": "Other"}, id=first["id"]))
    asha.send(asha.record({"study_number": "P1"}, form="Patients"))
    camp.do(f"records/{rest[0]['id']}/review", {"decision": "set_aside", "reason": "A test"})
    lines = {r["instrument_id"]: r for r in camp.get("records/counts")["items"]}
    house, patients = lines[camp.titles["House"]], lines[camp.titles["Patients"]]
    # Three houses, one refusal and one without a village. The second copy is not another house.
    assert (house["received"], house["refused_consent"], house["set_aside"]) == (5, 1, 1)
    assert house["waiting"] == 2, "The conflict, and the one without a village"
    assert (patients["received"], patients["waiting"]) == (1, 0)


def test_a_decision_is_written_beside_the_record(camp: Camp) -> None:
    juma = camp.phone(camp.operator())
    [record] = houses(juma, 1)
    juma.send(record)
    before = camp.run("SELECT answers, sent_sha256, completed_at FROM submissions")
    at = f"records/{record['id']}/review"
    shown: Json = {}
    for decision, reason in (("flagged", "Ask Juma"), ("accepted", "He is sure")):
        for _ in range(2):  # The second is the same request after a lost answer.
            shown = camp.do(at, {"decision": decision, "reason": reason})
        assert shown["state"] == decision
    assert [(r["decision"], r["reason"]) for r in shown["reviews"]] == [
        ("accepted", "He is sure"),
        ("flagged", "Ask Juma"),
    ]
    assert camp.run("SELECT answers, sent_sha256, completed_at FROM submissions") == before
    assert camp.client.post(f"{camp.at}/{at}", json={"decision": "accepted"}).status_code == 422
    empty = {"decision": "accepted", "reason": "  "}
    assert camp.client.post(f"{camp.at}/{at}", json=empty).status_code == 422


def test_a_conflict_ends_by_choosing_and_can_be_chosen_again(camp: Camp) -> None:
    juma = camp.phone(camp.operator())
    first = juma.record({"village": "Bahi"})
    second = juma.record({"village": "Chamwino"}, id=first["id"])
    juma.send(first, second)
    [a, b] = camp.get(f"records/{first['id']}")["copies"]
    assert a == first["id"]
    assert camp.get(f"records/{b}")["copies"] == [a, b]
    refused = camp.client.post(
        f"{camp.at}/records/{a}/review", json={"decision": "accepted", "reason": "x"}
    )
    assert refused.json()["type"] == "choose_a_copy"

    def states() -> list[str]:
        return [camp.get(f"records/{id}")["state"] for id in (a, b)]

    kept = camp.do(f"records/{a}/choose", {"keep": b, "reason": "The later one"})
    assert (kept["id"], kept["answers"], states()) == (
        b,
        {"village": "Chamwino"},
        ["set_aside", "accepted"],
    )
    wrong = camp.client.post(
        f"{camp.at}/records/{a}/review", json={"decision": "accepted", "reason": "Both"}
    )
    assert wrong.json()["type"] == "choose_a_copy", "Never two that count"
    camp.do(f"records/{b}/review", {"decision": "flagged", "reason": "Ask him"})
    camp.do(f"records/{b}/choose", {"keep": a, "reason": "The first after all"})
    assert states() == ["accepted", "set_aside"]
    third = juma.record({"village": "Kongwa"}, id=first["id"])
    juma.send(third)
    assert states() == ["conflict", "conflict"], "A new copy asks the question again"
    assert camp.count("submissions") == 3


def test_what_cannot_be_chosen(camp: Camp) -> None:
    juma = camp.phone(camp.operator())
    alone, first = houses(juma, 2)
    juma.send(alone, first, juma.record({"village": "X"}, id=first["id"]))
    body = {"keep": alone["id"], "reason": "x"}
    at = f"{camp.at}/records"
    assert camp.client.post(f"{at}/{alone['id']}/choose", json=body).json()["type"] == "no_conflict"
    other = camp.client.post(f"{at}/{first['id']}/choose", json=body)
    assert other.json()["type"] == "copy_not_found"


def test_an_accepted_record_waits_again_when_its_number_comes_back(camp: Camp) -> None:
    juma = camp.phone(camp.operator())
    one, two = (juma.record({"study_number": "P1", "weight": n}, form="Patients") for n in (1, 2))
    juma.send(one)
    camp.do(f"records/{one['id']}/review", {"decision": "accepted", "reason": "Fine"})
    juma.send(two)
    assert camp.get(f"records/{one['id']}")["state"] == "review"
    camp.do(f"records/{one['id']}/review", {"decision": "set_aside", "reason": "Typed wrongly"})
    juma.send(juma.record({"study_number": "P1", "weight": 3}, form="Patients"))
    assert camp.get(f"records/{one['id']}")["state"] == "set_aside", "That was decided"
