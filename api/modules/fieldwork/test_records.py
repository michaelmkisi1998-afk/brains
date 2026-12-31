"""What the researcher sees of the records, and decides about them."""

from datetime import UTC, date, datetime
from itertools import pairwise
from typing import Any
from uuid import UUID, uuid4

import pytest

from core.database import transaction
from modules.fieldwork import records
from modules.fieldwork.field_for_tests import Camp, Handset, ask, sha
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
    before = camp.run("SELECT answers, sent_mark, completed_at FROM submissions")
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
    assert camp.run("SELECT answers, sent_mark, completed_at FROM submissions") == before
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

    def numbers() -> tuple[int, int, int]:
        [line] = camp.get("records/counts")["items"]
        listed = camp.get("records?state=waiting")["items"]
        return line["waiting"], len(listed), line["set_aside"]

    assert numbers() == (1, 1, 0), "One record waits, however many copies it has"
    kept = camp.do(f"records/{a}/choose", {"keep": b, "seen": [a, b], "reason": "The later one"})
    assert (kept["id"], kept["answers"], states()) == (
        b,
        {"village": "Chamwino"},
        ["set_aside", "accepted"],
    )
    assert numbers() == (0, 0, 0), "A copy of it counts, so the record is not set aside"
    wrong = camp.client.post(
        f"{camp.at}/records/{a}/review", json={"decision": "accepted", "reason": "Both"}
    )
    assert wrong.json()["type"] == "choose_a_copy", "Never two that count"
    camp.do(f"records/{b}/review", {"decision": "flagged", "reason": "Ask him"})
    camp.do(f"records/{b}/choose", {"keep": a, "seen": [b, a], "reason": "The first after all"})
    assert states() == ["accepted", "set_aside"]
    third = juma.record({"village": "Kongwa"}, id=first["id"])
    juma.send(third)
    assert states() == ["conflict", "conflict"], "A new copy asks the question again"
    body = {"keep": a, "seen": [a, b], "reason": "x"}
    unseen = camp.client.post(f"{camp.at}/records/{a}/choose", json=body)
    assert (unseen.status_code, unseen.json()["type"]) == (409, "another_copy")
    assert states() == ["conflict", "conflict"], "Nothing is set aside that nobody saw"
    assert camp.count("submissions") == 3


def test_what_cannot_be_chosen(camp: Camp) -> None:
    juma = camp.phone(camp.operator())
    alone, first = houses(juma, 2)
    juma.send(alone, first, juma.record({"village": "X"}, id=first["id"]))
    body = {"keep": alone["id"], "seen": [alone["id"]], "reason": "x"}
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


def arrive(camp: Camp, like: Json, *moments: str) -> None:
    """The same record again, as if it had arrived at these moments."""
    for at in moments:
        camp.run(
            "INSERT INTO submissions (id, project_id, instrument_id, instrument_version_id, "
            "enumerator_id, device_id, answers, consent_given, sent_mark, created_at) "
            "SELECT uuidv7(), project_id, instrument_id, instrument_version_id, enumerator_id, "
            "device_id, answers, consent_given, sent_mark, CAST(:at AS timestamptz) "
            "FROM submissions WHERE id = :i",
            at=at,
            i=like["id"],
        )


def test_each_day_begins_at_midnight_in_tanzania(camp: Camp) -> None:
    """There it is three hours later than in UTC, so a day ends at 21:00 UTC."""
    ids = {name: camp.operator(name) for name in ("Juma", "Asha")}
    juma, asha = (camp.phone(id) for id in ids.values())
    [house], [other] = houses(juma, 1), houses(asha, 1)
    patient = juma.record({"study_number": "P1"}, form="Patients")
    juma.send(house, patient, juma.record({"village": "Another copy"}, id=house["id"]))
    asha.send(other)
    arrive(camp, house, "2025-03-01T20:59:59.999999Z", "2025-03-01T21:00:00Z")
    arrive(camp, other, "2025-03-02T20:59:59Z", "2025-03-02T21:00:00Z", "2025-02-28T21:00:00Z")
    arrive(camp, patient, "2025-03-02T10:00:00Z", "2025-02-28T20:59:59Z")

    def days(now: datetime, count: int, **only: str) -> list[tuple[int, int]]:
        chosen = {k: UUID(only[k]) if k in only else None for k in ("form", "operator")}
        with transaction(project=camp.project) as db:
            found = records.by_day(db, camp.project, **chosen, days=count, now=now)
        assert found.time_zone == "Africa/Dar_es_Salaam"
        return [(d.day.day, d.received) for d in found.items]

    before = datetime(2025, 3, 2, 20, 59, 59, tzinfo=UTC)
    # 1 March: one house just before midnight, and one that came as the day began.
    assert days(before, 3) == [(28, 1), (1, 2), (2, 3)]
    after = datetime(2025, 3, 2, 21, 0, tzinfo=UTC)
    assert days(after, 3) == [(1, 2), (2, 3), (3, 1)], "The next day has begun"
    assert days(before, 3, form=camp.titles["House"]) == [(28, 0), (1, 2), (2, 2)]
    assert days(before, 3, operator=ids["Asha"]) == [(28, 0), (1, 1), (2, 1)]
    assert days(before, 3, form=camp.titles["Patients"], operator=ids["Asha"])[2] == (2, 0)


def test_the_days_as_the_screen_asks_for_them(camp: Camp) -> None:
    juma = camp.phone(camp.operator())
    juma.send(*houses(juma, 2), juma.record({}, consent=False))
    found = camp.get("records/days")
    assert len(found["items"]) == 30
    assert found["items"][-1]["received"] == 3, "The refusal too"
    days = [date.fromisoformat(d["day"]) for d in found["items"]]
    assert [(b - a).days for a, b in pairwise(days)] == [1] * 29
    assert len(camp.get("records/days?days=90")["items"]) == 90
    for wrong in ("0", "91", "x"):
        assert camp.client.get(f"{camp.at}/records/days?days={wrong}").status_code == 422
    nobody = camp.get(f"records/days?operator={uuid4()}")["items"]
    assert sum(d["received"] for d in nobody) == 0


def test_a_photo_in_a_group_says_which_row_it_is_from(camp: Camp) -> None:
    questions = [ask("goat", "image"), ask("owner", "image", identifier=True)]
    group = ask("goats", "repeat_group", questions=questions)
    camp.publish("Goats", {"sections": [{"title": {"en": "G"}, "questions": [group]}]})
    juma = camp.phone(camp.operator("Juma", "Goats"))
    rows = [{"goat": sha(b"one")}, {}, {"goat": sha(b"two"), "owner": sha(b"who")}]
    record = juma.record({"goats": rows}, form="Goats")
    juma.send(record)
    shown = camp.get(f"records/{record['id']}")["media"]
    found = sorted((m["question_key"], m["row"]) for m in shown)
    assert found == [("goat", 0), ("goat", 2), ("owner", None)]
