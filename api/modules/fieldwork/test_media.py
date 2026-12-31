"""Photos and sound of a record. The virus check is replaced here, and is tested in
core/test_field_media.py in the real sandbox."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from typing import Any

import httpx2 as httpx
import pytest

from core import files, jobs, store
from core.sandbox import Reason, SandboxError
from modules.fieldwork.field_for_tests import JPEG, SOUND, Camp, Handset, sha, upload
from modules.fieldwork.field_for_tests import camp as camp
from modules.fieldwork.field_for_tests import tries as tries

pytestmark = [pytest.mark.database, pytest.mark.usefixtures("bucket")]
Json = dict[str, Any]


@pytest.fixture(autouse=True)
def checked(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Which types were checked. It says that everything is clean."""
    seen: list[str] = []
    monkeypatch.setattr(files, "check_file", lambda data, type: seen.append(type))  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    return seen


@pytest.fixture
def juma(camp: Camp) -> Handset:
    return camp.phone(camp.operator("Juma", "House"))


def pictured(juma: Handset, **other: Any) -> Json:
    record = juma.record({"village": "Bahi", "picture": sha(JPEG), "voice": sha(SOUND)} | other)
    [answer] = juma.send(record)
    assert (answer["status"], answer["complete"]) == ("accepted", False)
    assert [(m["question_key"], m["state"]) for m in answer["media"]] in (
        [("picture", "needed"), ("voice", "needed")],
        [("voice", "needed"), ("picture", "needed")],
    )
    return record


def states(answer: Json) -> dict[str, str]:
    return {m["question_key"]: m["state"] for m in answer["media"]}


def test_a_record_is_complete_only_when_all_of_it_has_arrived(
    camp: Camp, juma: Handset, checked: list[str]
) -> None:
    record = pictured(juma)
    upload(juma.ask(record, "picture", JPEG), JPEG)
    assert not juma.standing(record)["complete"]
    sent = juma.confirm(record, "picture", JPEG).json()
    assert (sent["state"], sent["complete"]) == ("checking", False), "Not believed yet"
    camp.post.deliver()
    assert states(juma.standing(record)) == {"picture": "arrived", "voice": "needed"}
    assert not juma.standing(record)["complete"]
    upload(juma.ask(record, "voice", SOUND, "m4a"), SOUND)
    juma.confirm(record, "voice", SOUND)
    camp.post.deliver()
    assert juma.standing(record)["complete"]
    assert juma.send(record)[0]["complete"], "Also if the phone sends the record again"
    assert checked == ["jpeg", "m4a"]
    for key, data in (("picture", JPEG), ("voice", SOUND)):
        answer = juma.confirm(record, key, data).json()
        assert (answer["state"], answer["complete"]) == ("arrived", True)
    assert juma.ask(record, "picture", JPEG).json()["upload"] is None


def test_a_lost_answer_at_every_step_loses_and_doubles_nothing(camp: Camp, juma: Handset) -> None:
    record = pictured(juma)
    juma.send(record)
    first, second = (juma.ask(record, "picture", JPEG) for _ in range(2))
    assert second.json()["upload"], "A lost link is given again"
    upload(first, JPEG)
    upload(second, JPEG)
    for _ in range(3):
        assert juma.confirm(record, "picture", JPEG).json()["state"] == "checking"
    camp.post.deliver()
    for _ in range(2):
        assert juma.confirm(record, "picture", JPEG).json()["state"] == "arrived"
    assert camp.count("submission_media") == 2
    assert camp.run("SELECT status FROM files WHERE project_id = :p") == [("clean",)]
    kept = [k for k in store.stored() if k.startswith("files/")]
    assert len(kept) == 1
    assert store.read(kept[0], 1000) == JPEG


def test_asking_twice_at_once_makes_one_file(camp: Camp, juma: Handset) -> None:
    record = pictured(juma)
    with ThreadPoolExecutor(6) as pool:
        waiting = [pool.submit(juma.ask, record, "picture", JPEG) for _ in range(6)]
    assert [w.result().status_code for w in waiting] == [200] * 6
    assert len(camp.run("SELECT 1 FROM files WHERE project_id = :p")) == 1


def test_confirming_without_sending_can_be_put_right(camp: Camp, juma: Handset) -> None:
    record = pictured(juma)
    assert juma.confirm(record, "picture", JPEG).json()["state"] == "needed"
    juma.ask(record, "picture", JPEG)
    juma.confirm(record, "picture", JPEG)
    camp.post.deliver()
    assert states(juma.standing(record))["picture"] == "needed"
    upload(juma.ask(record, "picture", JPEG), JPEG)
    juma.confirm(record, "picture", JPEG)
    camp.post.deliver()
    assert states(juma.standing(record))["picture"] == "arrived"


def test_other_bytes_than_the_record_names_never_arrive(camp: Camp, juma: Handset) -> None:
    record = pictured(juma)
    changed = JPEG[:-1] + b"X"
    upload(juma.ask(record, "picture", JPEG), changed)
    juma.confirm(record, "picture", JPEG)
    camp.post.deliver()
    assert states(juma.standing(record))["picture"] == "needed", "The phone sends it again"
    assert not [k for k in store.stored() if k.startswith("files/")]


def test_an_upload_that_nobody_finished_can_begin_again(camp: Camp, juma: Handset) -> None:
    record = pictured(juma)
    juma.ask(record, "picture", JPEG)
    camp.run("ALTER TABLE files DISABLE TRIGGER t1_touch")
    camp.run("UPDATE files SET updated_at = now() - interval '3 hours' WHERE project_id = :p")
    camp.run("ALTER TABLE files ENABLE TRIGGER t1_touch")
    camp.run("UPDATE jobs SET not_before = now() - interval '1 hour' WHERE kind = 'file_tidy'")
    jobs.sweep()
    camp.post.deliver()
    assert camp.run("SELECT status FROM files WHERE project_id = :p") == [("rejected",)]
    assert states(juma.standing(record))["picture"] == "needed"
    upload(juma.ask(record, "picture", JPEG), JPEG)
    juma.confirm(record, "picture", JPEG)
    camp.post.deliver()
    assert states(juma.standing(record))["picture"] == "arrived"


@pytest.mark.parametrize("what", ["virus", "wrong_type"])
def test_a_harmful_file_is_not_kept_and_the_phone_is_told(
    camp: Camp, juma: Handset, monkeypatch: pytest.MonkeyPatch, what: Reason
) -> None:
    record = pictured(juma)

    def check(data: bytes, type: str) -> Reason:
        return what

    monkeypatch.setattr(files, "check_file", check)
    upload(juma.ask(record, "picture", JPEG), JPEG)
    juma.confirm(record, "picture", JPEG)
    camp.post.deliver()
    again = juma.ask(record, "picture", JPEG).json()
    assert (again["state"], again["upload"], again["complete"]) == ("refused", None, False)
    assert again["reason"]
    assert store.stored() == set()


def test_a_photo_with_the_wrong_type_can_be_sent_with_the_right_one(
    camp: Camp, juma: Handset, monkeypatch: pytest.MonkeyPatch
) -> None:
    record = pictured(juma)

    def check(data: bytes, type: str) -> Reason | None:
        return "wrong_type" if type == "jpeg" else None

    monkeypatch.setattr(files, "check_file", check)
    for type, state in (("jpeg", "refused"), ("heic", "arrived")):
        upload(juma.ask(record, "picture", JPEG, type), JPEG)
        juma.confirm(record, "picture", JPEG)
        camp.post.deliver()
        assert states(juma.standing(record))["picture"] == state


def test_a_check_that_fails_is_tried_again(
    camp: Camp, juma: Handset, monkeypatch: pytest.MonkeyPatch
) -> None:
    record = pictured(juma)

    def broken(data: bytes, type: str) -> Reason:
        raise SandboxError("Out of memory")

    with monkeypatch.context() as m:
        m.setattr(files, "check_file", broken)
        upload(juma.ask(record, "picture", JPEG), JPEG)
        juma.confirm(record, "picture", JPEG)
        camp.post.deliver()
    assert states(juma.standing(record))["picture"] == "checking"
    camp.run(
        "UPDATE jobs SET created_at = now() - :d, status = 'failed', finished_at = now(), "
        "error_type = 'X' WHERE kind = 'field_check'",
        d=timedelta(hours=1),
    )
    juma.confirm(record, "picture", JPEG)
    camp.post.deliver()
    assert states(juma.standing(record))["picture"] == "arrived"


def test_a_conflicting_copy_has_its_own_files(camp: Camp, juma: Handset) -> None:
    first = pictured(juma)
    second = juma.record({"village": "Bahi", "picture": sha(b"other")}, id=first["id"])
    [answer] = juma.send(second)
    assert (answer["status"], states(answer)) == ("conflict", {"picture": "needed"})
    assert juma.ask(first, "picture", b"other").status_code == 404
    data = JPEG + b"other"
    assert juma.ask(second, "picture", data).status_code == 404
    upload(juma.ask(second, "picture", b"other"), b"other")
    juma.confirm(second, "picture", b"other")
    camp.post.deliver()
    assert juma.standing(second)["complete"]
    assert not juma.standing(first)["complete"]


def test_what_a_phone_may_not_ask(camp: Camp, juma: Handset) -> None:
    record = pictured(juma)
    unsaved = juma.record({"picture": sha(JPEG)})
    assert juma.ask(unsaved, "picture", JPEG).json()["type"] == "media_unknown"
    assert juma.ask(record, "voice", JPEG).json()["type"] == "media_unknown"
    assert juma.ask(record, "picture", JPEG, "m4a").json()["type"] == "wrong_type"
    large = juma.ask(record, "picture", JPEG, bytes=files.MOST_BYTES + 1)
    assert (large.status_code, large.json()["type"]) == (413, "file_too_large")
    assert juma.ask(record, "picture", JPEG, "exe").status_code == 422


def test_too_much_in_a_day_comes_later(
    camp: Camp, juma: Handset, tries: dict[str, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    record = pictured(juma)
    monkeypatch.setattr(files, "MOST_FIELD_BYTES_A_DAY", len(JPEG))
    assert juma.ask(record, "voice", SOUND, "m4a", bytes=len(JPEG) + 1).status_code == 429
    for _ in range(3):
        assert juma.ask(record, "picture", JPEG).status_code == 200, "The same file counts once"
    assert max(tries.values()) == len(JPEG)


@pytest.mark.parametrize(
    ("limit", "most"),
    [
        ("MOST_FIELD_FILES_A_DAY", 1),
        ("MOST_FIELD_UNFINISHED", 1),
        ("MOST_PROJECT_FIELD_UNFINISHED", 1),
        ("MOST_OWNER_FIELD_FILES_A_DAY", 1),
        ("MOST_OWNER_FIELD_BYTES_A_DAY", len(JPEG) + len(SOUND) - 1),
    ],
)
def test_the_other_limits_leave_the_files_on_the_phone(
    camp: Camp, juma: Handset, monkeypatch: pytest.MonkeyPatch, limit: str, most: int
) -> None:
    record = pictured(juma)
    monkeypatch.setattr(files, limit, most)
    upload(juma.ask(record, "picture", JPEG), JPEG)
    refused = juma.ask(record, "voice", SOUND, "m4a")
    assert (refused.status_code, refused.json()["type"]) == (429, "too_many_uploads")
    assert int(refused.headers["retry-after"]) > 0
    assert juma.ask(record, "picture", JPEG).status_code == 200, "One that began may finish"
    monkeypatch.setattr(files, limit, most * 100)
    assert juma.ask(record, "voice", SOUND, "m4a").status_code == 200, "A refusal did not count"


def test_field_files_never_use_up_what_chapters_need(
    camp: Camp, juma: Handset, tries: dict[str, int]
) -> None:
    record = pictured(juma)
    upload(juma.ask(record, "picture", JPEG), JPEG)
    juma.confirm(record, "picture", JPEG)
    camp.post.deliver()
    assert tries["field_bytes"] == len(JPEG)
    assert "file_bytes" not in tries
    [(kind,)] = camp.run("SELECT kind FROM jobs WHERE project_id = :p AND kind LIKE '%check'")
    assert kind in jobs.LAST


def test_who_sees_a_photo(camp: Camp, juma: Handset) -> None:
    record = pictured(juma)
    for key, data, type in (("picture", JPEG, "jpeg"), ("voice", SOUND, "m4a")):
        upload(juma.ask(record, key, data, type), data)
        juma.confirm(record, key, data)
    camp.post.deliver()
    at = f"records/{record['id']}"
    shown = {m["question_key"]: m for m in camp.get(at)["media"]}
    assert (shown["picture"]["identifying"], shown["voice"]["identifying"]) == (False, True)
    link = camp.get(f"{at}/media/{shown['picture']['id']}/download")
    got = httpx.get(link["url"])
    assert (got.content, got.headers["content-type"]) == (JPEG, "image/jpeg")
    assert got.headers["content-disposition"].startswith("attachment")
    closed = camp.client.get(f"{camp.at}/{at}/media/{shown['voice']['id']}/download")
    assert (closed.status_code, closed.json()["type"]) == (409, "identifying")
    [voice] = camp.do(f"{at}/identity")["media"]
    assert httpx.get(voice["url"]).content == SOUND
    levels = dict(camp.run("SELECT media_type, sensitivity FROM files WHERE project_id = :p"))  # pyright: ignore[reportArgumentType]
    assert levels == {"image/jpeg": "project", "audio/mp4": "sensitive"}


def test_a_photo_cannot_be_opened_as_an_uploaded_document(camp: Camp, juma: Handset) -> None:
    """That way would show an identifying file with nothing written down."""
    record = pictured(juma)
    juma.ask(record, "voice", SOUND, "m4a")
    [(id,)] = camp.run("SELECT id FROM files WHERE project_id = :p")
    for method, end in (("GET", ""), ("GET", "/download"), ("POST", "/complete")):
        assert camp.client.request(method, f"{camp.at}/files/{id}{end}").status_code == 404
    assert camp.get("files")["items"] == []
