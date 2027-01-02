"""Records from a phone: nothing is lost, nothing is doubled, and a bad one stops nobody."""

import json
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from uuid import UUID, uuid4

import pytest

from modules.fieldwork import limits, media, receiving
from modules.fieldwork.field_for_tests import SYNC, Camp, Handset, sha
from modules.fieldwork.field_for_tests import camp as camp
from modules.fieldwork.field_for_tests import tries as tries
from modules.fieldwork.models import Media

pytestmark = pytest.mark.database
Json = dict[str, Any]
BAHI: Json = {"village": "Bahi", "head": "Neema Mfano", "people": [{"called": "Asha", "age": 7}]}
NAMES = ("Neema", "Asha")


@pytest.fixture
def juma(camp: Camp) -> Handset:
    return camp.phone(camp.operator())


def stored(camp: Camp, record: Json) -> Any:
    [row] = camp.run("SELECT * FROM submissions WHERE id = :i", i=record["id"])
    return row


def test_a_record_is_saved_with_its_names_apart(camp: Camp, juma: Handset) -> None:
    record = juma.record(BAHI)
    [answer] = juma.send(record)
    assert answer == {
        "id": record["id"],
        "sha256": record["sha256"],
        "status": "accepted",
        "reason": None,
        "marked": False,
        "complete": True,
        "media": [],
    }
    row = stored(camp, record)
    assert row.answers == {"village": "Bahi", "people": [{"age": 7}]}
    assert (row.consent_given, row.state, row.sent_text_enc) == (True, "new", None)
    assert row.sent_mark == media.mark_of(record["sha256"])
    assert row.sent_mark.hex() != record["sha256"], "A plain checksum lets someone try numbers"
    assert row.completed_at.isoformat() == "2026-12-30T05:20:00+00:00"
    apart = camp.run("SELECT value_enc FROM submission_identifiers WHERE project_id = :p")
    assert len(apart) == 2
    assert not any(name.encode() in r.value_enc for r in apart for name in NAMES)
    opened = camp.do(f"records/{record['id']}/identity")
    assert {a["question_key"]: a["value"] for a in opened["answers"]} == {
        "head": "Neema Mfano",
        "called": [[0, "Asha"]],
    }


def test_the_same_record_again_is_saved_already(camp: Camp, juma: Handset) -> None:
    record = juma.record(BAHI)
    statuses = [juma.send(record)[0]["status"] for _ in range(3)]
    statuses += [a["status"] for a in juma.send(record, record)]
    assert statuses == ["accepted", *["already_saved"] * 4]
    assert (camp.count("submissions"), camp.count("submission_identifiers")) == (1, 2)
    events = camp.run(
        "SELECT outcome FROM submission_sync_events WHERE project_id = :p ORDER BY id"
    )
    assert [e.outcome for e in events] == ["accepted", "repeated"], "Repeats cannot fill the table"


def test_one_record_sent_many_times_at_once_is_saved_once(camp: Camp, juma: Handset) -> None:
    records = [juma.record(BAHI | {"village": f"V{n}"}) for n in range(4)]
    with ThreadPoolExecutor(6) as pool:
        # In different orders, which could make two requests wait for each other.
        ways = [records, records[::-1]] * 3
        waiting = [pool.submit(juma.send, *some) for some in ways]
    done = [w.result() for w in waiting]
    for record in records:
        found = [a["status"] for answers in done for a in answers if a["id"] == record["id"]]
        assert sorted(found) == ["accepted", *["already_saved"] * 5]
    assert (camp.count("submissions"), camp.count("submission_identifiers")) == (4, 8)


def test_a_conflict_keeps_both_copies(camp: Camp, juma: Handset) -> None:
    first = juma.record(BAHI)
    second = juma.record(BAHI | {"village": "Chamwino", "head": "Zuhura"}, id=first["id"])
    assert juma.send(first)[0]["status"] == "accepted"
    [answer] = juma.send(second)
    assert (answer["status"], answer["complete"], answer["marked"]) == ("conflict", True, True)
    assert (answer["id"], answer["sha256"]) == (second["id"], second["sha256"])
    assert juma.send(second)[0]["status"] == "conflict", "After a lost answer"
    rows = camp.run("SELECT * FROM submissions WHERE project_id = :p ORDER BY copy_of NULLS FIRST")
    assert [r.answers["village"] for r in rows] == ["Bahi", "Chamwino"]
    assert [r.copy_of for r in rows] == [None, UUID(first["id"])]
    assert {r.state for r in rows} == {"conflict"}
    names = camp.do(f"records/{rows[1].id}/identity")["answers"]
    assert names[0]["value"] == "Zuhura"
    for one in (first, second):
        assert juma.standing(one)["saved"]


def test_different_copies_at_once_are_all_kept(camp: Camp, juma: Handset) -> None:
    id = str(uuid4())
    copies = [juma.record(BAHI | {"village": f"V{n}"}, id=id) for n in range(4)] * 2
    with ThreadPoolExecutor(8) as pool:
        done = [a["status"] for [a] in pool.map(juma.send, copies)]
    assert done.count("accepted") == 1
    assert set(done) <= {"accepted", "already_saved", "conflict"}
    rows = camp.run("SELECT answers, copy_of, state FROM submissions WHERE project_id = :p")
    assert sorted(r.answers["village"] for r in rows) == ["V0", "V1", "V2", "V3"]
    assert sum(r.copy_of is None for r in rows) == 1
    assert {r.state for r in rows} == {"conflict"}


def test_a_bad_record_does_not_hold_up_the_others(camp: Camp, juma: Handset) -> None:
    good = [juma.record(BAHI), juma.record(BAHI)]
    changed = juma.record(BAHI) | {"sha256": "0" * 64}
    unknown = juma.record(BAHI)
    text = str(unknown["text"]).replace(juma.forms["House"], str(uuid4()))
    unknown = juma.wrap(text, str(unknown["id"]))
    other_id = juma.wrap(good[0]["text"], str(uuid4()))
    large = juma.record({"village": "x" * limits.MOST_RECORD_BYTES})
    bad: list[Any] = [changed, unknown, other_id, large, "words", {}, None, {"id": 5}]
    bad.append(good[0] | {"text": "\x00"})
    bad.append(good[0] | {"more": 1})
    answers = juma.send(good[0], *bad, good[1])
    assert [a["status"] for a in answers] == ["accepted", *["refused"] * len(bad), "accepted"]
    reasons = [a["reason"] for a in answers[1:-1]]
    assert reasons == ["damaged", "unknown_form", "damaged", "too_large", *["damaged"] * 6]
    assert not any(a["complete"] for a in answers[1:-1]), "So the phone keeps them"
    assert answers[1]["id"] == changed["id"]
    assert camp.count("submissions") == 2


def test_a_fault_of_our_own_is_no_refusal(
    camp: Camp, juma: Handset, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    records = [juma.record(BAHI | {"village": f"V{n}"}) for n in range(3)]
    real = receiving.sort_out

    def broken(form: Any, sent: Any) -> Any:
        if sent.answers["village"] == "V1":
            raise RuntimeError(f"A fault with {sent.answers}")
        return real(form, sent)

    monkeypatch.setattr(receiving, "sort_out", broken)
    answers = juma.send(*records)
    assert [a["status"] for a in answers] == ["accepted", "try_again", "accepted"]
    monkeypatch.setattr(receiving, "sort_out", real)
    assert [a["status"] for a in juma.send(*records)] == [
        *("already_saved", "accepted", "already_saved"),
    ]
    errors = str(camp.run("SELECT * FROM error_events"))
    assert "Neema" not in errors


@pytest.mark.parametrize("stage", ["after the row", "before the answer"])
def test_a_crash_before_saving_is_repeated_without_loss_or_doubles(
    camp: Camp, juma: Handset, monkeypatch: pytest.MonkeyPatch, stage: str
) -> None:
    photo = sha(b"photo")
    records = [juma.record(BAHI | {"picture": photo}), juma.record(BAHI)]

    def stop(*_: Any) -> None:
        raise RuntimeError("The power went")

    with monkeypatch.context() as m:
        if stage == "after the row":
            m.setattr(receiving, "insert", _stops_at_media())
        else:
            m.setattr(receiving, "_mark_numbers", stop)
        quiet = Handset(
            type(juma.client)(juma.client.app, raise_server_exceptions=False), juma.forms
        )
        quiet.client.headers["authorization"] = juma.client.headers["authorization"]
        done = quiet.post(*records)
    if stage == "before the answer":
        assert done.status_code == 500
        assert camp.count("submissions") == 0
    else:
        # Half of a record is never saved: the one without a photo is there, the other is not.
        assert sorted(a["status"] for a in done.json()["results"]) == ["accepted", "try_again"]
        assert camp.count("submissions") == 1
    juma.send(*records)
    counts = [camp.count(t) for t in ("submissions", "submission_identifiers", "submission_media")]
    assert counts == [2, 4, 1]


def _stops_at_media() -> Any:
    real = receiving.insert

    def insert(table: Any) -> Any:
        if table is Media:
            raise RuntimeError("The power went")
        return real(table)

    return insert


def test_a_record_with_faults_is_saved_and_marked(camp: Camp, juma: Handset) -> None:
    record = juma.record({"people": [{"age": 200}]})
    [answer] = juma.send(record)
    assert (answer["status"], answer["marked"]) == ("accepted", True)
    row = stored(camp, record)
    assert (row.state, row.answers) == ("review", {"people": [{"age": 200}]})
    assert row.validation_flags == [
        {"key": "village", "what": "required"},
        {"key": "age", "what": "max", "row": 0},
    ]


def test_what_does_not_belong_is_kept_encrypted(camp: Camp, juma: Handset) -> None:
    record = juma.record({"village": "Ba\x00hi", "Neema's secret": "Asha"})
    assert juma.send(record)[0]["marked"]
    row = stored(camp, record)
    assert row.answers == {"village": "Bahi"}
    assert "Neema" not in str(row)
    assert b"Neema" not in row.sent_text_enc
    opened = camp.do(f"records/{record['id']}/identity")
    assert opened["sent_text"] == record["text"], "Letter for letter"
    assert sha(opened["sent_text"].encode()) == record["sha256"]


def test_a_replaced_or_returned_form_still_brings_in_its_records(camp: Camp) -> None:
    id = camp.operator("Juma", "House")
    phone = camp.phone(id)
    camp.publish(
        "House",
        {
            "sections": [
                {
                    "title": {"en": "New"},
                    "questions": [{"key": "other", "type": "short_text", "label": {"en": "Other"}}],
                }
            ]
        },
    )
    camp.give(id, "House", 2)
    camp.do(f"operators/{id}/forms/{camp.titles['House']}/take-back")
    camp.do(f"instruments/{camp.titles['House']}/archive")
    record = phone.record(BAHI)
    [answer] = phone.send(record)
    assert (answer["status"], answer["marked"]) == ("accepted", False)
    assert camp.get(f"records/{record['id']}")["number"] == 1


def test_a_form_that_was_never_given_is_unknown(camp: Camp) -> None:
    asha = camp.phone(camp.operator("Asha", "Patients"))
    juma = camp.phone(camp.operator("Juma", "House"))
    juma.forms = asha.forms
    [answer] = juma.send(juma.record({"study_number": "P1"}, form="Patients"))
    assert (answer["status"], answer["reason"]) == ("refused", "unknown_form")


def test_a_refusal_leaves_only_that_someone_refused(camp: Camp, juma: Handset) -> None:
    quiet = juma.record({}, consent=False)
    talkative = juma.record(BAHI | {"picture": sha(b"x")}, consent=False)
    for answer in juma.send(quiet, talkative):
        assert (answer["status"], answer["complete"]) == ("accepted", True)
    for record in (quiet, talkative):
        row = stored(camp, record)
        assert (row.answers, row.consent_given, row.sent_text_enc) == ({}, False, None)
    for table in ("submission_identifiers", "submission_media"):
        assert camp.count(table) == 0
    [line] = camp.get("records/counts")["items"]
    assert (line["received"], line["refused_consent"]) == (2, 2)


def test_two_records_with_one_study_number_are_both_marked(camp: Camp) -> None:
    juma, asha = camp.phone(camp.operator("Juma")), camp.phone(camp.operator("Asha"))
    one = juma.record({"study_number": "P-1"}, form="Patients")
    two = asha.record({"study_number": " P-1 "}, form="Patients")
    other = asha.record({"study_number": "P-2"}, form="Patients")
    assert not juma.send(one)[0]["marked"]
    assert [a["marked"] for a in asha.send(two, other)] == [True, False]
    first = camp.get(f"records/{one['id']}")
    assert (first["state"], first["same_number"]) == ("review", True)
    assert first["same_number_ids"] == [two["id"]]
    assert camp.get(f"records/{other['id']}")["same_number"] is False


def test_one_study_number_from_two_phones_at_once(camp: Camp) -> None:
    phones = [camp.phone(camp.operator(n)) for n in ("Juma", "Asha", "Zuhura")]
    records = [p.record({"study_number": "P-1"}, form="Patients") for p in phones]
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(Handset.send, phones, records))
    states = [camp.get(f"records/{r['id']}")["state"] for r in records]
    assert states == ["review"] * 3


def test_a_copy_of_a_record_is_not_a_second_patient(camp: Camp, juma: Handset) -> None:
    first = juma.record({"study_number": "P-1"}, form="Patients")
    second = juma.record({"study_number": "P-1", "weight": 3}, form="Patients", id=first["id"])
    juma.send(first, second)
    assert camp.get(f"records/{first['id']}")["same_number"] is False


def test_an_id_that_another_study_uses(camp: Camp, juma: Handset) -> None:
    """The phone keeps its record, and learns nothing about the other one."""
    record = juma.record(BAHI)
    juma.send(record)
    other = Camp(
        camp.client, camp.at.rsplit("/", 1)[0] + "/" + _second(camp), camp.owner, camp.post
    )
    other.publish(
        "House",
        {
            "sections": [
                {
                    "title": {"en": "H"},
                    "questions": [{"key": "village", "type": "short_text", "label": {"en": "V"}}],
                }
            ]
        },
    )
    asha = other.phone(other.operator("Asha"))
    [answer] = asha.send(asha.record({"village": "Bahi"}, id=record["id"]))
    assert (answer["status"], answer["reason"]) == ("refused", "id_taken")
    assert not asha.standing(record)["saved"]


def _second(camp: Camp) -> str:
    body = {"title": "Maize", "starting_point": "topic"}
    return camp.client.post("/api/v1/projects", json=body).json()["id"]


def test_too_many_at_once_or_in_a_day_tells_the_phone_what_to_do(
    camp: Camp, juma: Handset, monkeypatch: pytest.MonkeyPatch
) -> None:
    told = juma.me().json()["limits"]
    assert told["records"] == limits.MOST_RECORDS
    many = [juma.record(BAHI) for _ in range(limits.MOST_RECORDS + 1)]
    refused = juma.post(*many)
    assert (refused.status_code, refused.json()["type"]) == (413, "too_many_records")
    assert camp.count("submissions") == 0
    huge = juma.client.post(f"{SYNC}/records", content=b"x" * (told["batch_bytes"] + 1))
    assert (huge.status_code, huge.json()["type"]) == (413, "too_large")
    monkeypatch.setattr(receiving, "MOST_RECORDS_A_DAY", 2)
    juma.send(*many[:2])
    later = juma.post(many[2])
    assert (later.status_code, later.headers["retry-after"]) == (429, "3600")
    monkeypatch.setattr(receiving, "MOST_RECORDS_A_DAY", 3)
    assert juma.send(many[2])[0]["status"] == "accepted"


def test_a_small_record_with_endless_rows_is_kept_but_not_worked_out(
    camp: Camp, juma: Handset
) -> None:
    """Its rows cost the phone three letters each, and once cost the server a fault each."""
    record = juma.record({"village": "Bahi", "people": [{}] * 40_000})
    assert juma.send(record)[0]["status"] == "accepted"
    row = stored(camp, record)
    assert (row.state, row.answers) == ("review", {})
    assert row.validation_flags == [{"key": "", "what": "too_big"}]
    assert camp.do(f"records/{record['id']}/identity")["sent_text"] == record["text"]
    assert juma.standing(record)["saved"]
    assert juma.me().json()["limits"]["group_rows"] == 200


def test_the_standing_of_one_record_is_told_once(camp: Camp, juma: Handset) -> None:
    record = juma.record(BAHI)
    juma.send(record)
    name = {k: record[k] for k in ("id", "sha256")}

    def ask(names: list[Json]) -> Any:
        return juma.client.post(f"{SYNC}/records/standing", json={"records": names})

    assert len(ask([name] * 50).json()["results"]) == 1
    assert ask([name] * 51).status_code == 422


def test_the_largest_record_fits_in_a_request(camp: Camp, juma: Handset) -> None:
    """JSON inside JSON grows most when every letter is a quotation mark."""
    empty = len(juma.record({"village": ""})["text"])
    record = juma.record({"village": '"' * ((limits.MOST_RECORD_BYTES - empty) // 2)})
    assert len(record["text"]) > limits.MOST_RECORD_BYTES - 3
    assert len(json.dumps(record)) < limits.MOST_RECORD_BYTES * 2.6
    assert juma.send(record)[0]["status"] == "accepted"


def test_nothing_private_is_logged_or_written_down(
    camp: Camp, juma: Handset, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    record = juma.record(BAHI | {"village": 5})
    juma.send(record, juma.record(BAHI) | {"sha256": "0" * 64})
    camp.do(f"records/{record['id']}/identity")
    token = juma.client.headers["authorization"].split()[1]
    kept = caplog.text
    for table in (
        "audit_events",
        "jobs",
        "idempotency_keys",
        "error_events",
        "submission_sync_events",
    ):
        kept += str(camp.run(f"SELECT * FROM {table}"))  # noqa: S608
    for word in (*NAMES, "Bahi", token):
        assert word not in kept
    [look] = camp.run(
        "SELECT * FROM audit_events WHERE project_id = :p AND action = 'record.identity_opened'"
    )
    assert (str(look.target_id), look.details) == (record["id"], {})
