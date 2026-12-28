"""Uploads on a real database and file store. The sandbox is replaced here, and is tested in
test_file_sandbox.py."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from email.message import Message
from hashlib import sha256
from typing import Any
from urllib.parse import unquote
from uuid import UUID, uuid4

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from conftest import Browser, Post, Researcher
from core import files, jobs, store
from core.database import transaction
from core.files_for_tests import pdf, word
from core.models import File
from core.problems import Problem
from core.sandbox import NoVirusList, Reason, SandboxError

pytestmark = [pytest.mark.database, pytest.mark.usefixtures("bucket")]


@pytest.fixture(autouse=True)
def checked(monkeypatch: pytest.MonkeyPatch) -> list[tuple[bytes, str]]:
    """What was given to the check. It says that everything is clean."""
    seen: list[tuple[bytes, str]] = []

    def check(data: bytes, type: str) -> None:
        seen.append((data, type))

    monkeypatch.setattr(files, "check_file", check)
    return seen


def answer(monkeypatch: pytest.MonkeyPatch, what: Reason | Exception) -> None:
    def check(data: bytes, type: str) -> Reason:
        if isinstance(what, Exception):
            raise what
        return what

    monkeypatch.setattr(files, "check_file", check)


def project(client: TestClient) -> str:
    body = {"title": "Water", "starting_point": "topic"}
    return f"/api/v1/projects/{client.post('/api/v1/projects', json=body).json()['id']}/files"


def about(data: bytes, **other: Any) -> dict[str, Any]:
    body = {"name": "My proposal.docx", "type": "docx", "bytes": len(data)}
    return body | {"sha256": sha256(data).hexdigest()} | other


def upload(client: TestClient, at: str, data: bytes, **other: Any) -> str:
    """Asks, sends and completes. Returns the address of the file."""
    asked = client.post(at, json=about(data, **other)).json()
    assert httpx.put(asked["upload"]["url"], content=data).status_code == 200
    address = f"{at}/{asked['file']['id']}"
    sent = client.post(f"{address}/complete")
    assert (sent.status_code, sent.json()["status"]) == (202, "scanning")
    return address


def row(address: str) -> File:
    parts = address.split("/")
    with transaction(project=UUID(parts[4])) as db:
        return files.get(db, UUID(parts[4]), UUID(parts[6]))


def mine(address: str) -> set[str]:
    """What the store holds for this file, and in the waiting area."""
    id = address.split("/")[-1]
    return {k for k in store.stored() if id in k or k.startswith("waiting/")}


def later(owner: Engine, address: str, hours: float) -> None:
    """Moves this file and its jobs into the past."""
    values = {"i": address.split("/")[-1], "h": timedelta(hours=hours)}
    with owner.begin() as c:
        c.execute(text("ALTER TABLE files DISABLE TRIGGER t1_touch"))
        c.execute(text("UPDATE files SET updated_at = updated_at - :h WHERE id = :i"), values)
        c.execute(text("ALTER TABLE files ENABLE TRIGGER t1_touch"))
        c.execute(
            text(
                "UPDATE jobs SET not_before = not_before - :h, created_at = created_at - :h, "
                "heartbeat_at = heartbeat_at - :h WHERE input ->> 'file' = :i"
            ),
            values,
        )


def test_a_file_comes_back_byte_for_byte(
    researcher: Researcher, post: Post, checked: list[tuple[bytes, str]]
) -> None:
    client = researcher("files-round@example.com")
    data = word("Maji " * 5000)
    address = upload(client, project(client), data)
    assert client.get(f"{address}/download").status_code == 409, "Not before the check"
    post.deliver()
    shown = client.get(address).json()
    assert (shown["status"], shown["reason"], shown["bytes"]) == ("clean", None, len(data))
    assert checked == [(data, "docx")]
    got = httpx.get(client.get(f"{address}/download").json()["url"])
    assert sha256(got.content).digest() == sha256(data).digest()
    assert got.headers["content-type"] == files.MEDIA["docx"]
    assert got.headers["content-disposition"].startswith('attachment; filename="My proposal.docx"')
    assert mine(address) == {f"files/{address.split('/')[4]}/{address.split('/')[6]}"}


def test_the_link_takes_only_the_promised_size_and_place(researcher: Researcher) -> None:
    client = researcher("files-link@example.com")
    asked = client.post(project(client), json=about(b"12345")).json()["upload"]["url"]
    assert httpx.put(asked, content=b"123456").status_code == 403
    assert httpx.put(asked, content=b"1234").status_code == 403
    other = asked.replace("waiting/", "files/")
    assert httpx.put(other, content=b"12345").status_code == 403
    assert httpx.get(asked).status_code == 403
    assert "X-Amz-Expires=300" in asked


@pytest.mark.parametrize("change", ["content", "size", "nothing sent"])
def test_what_arrives_must_be_what_was_promised(
    researcher: Researcher, post: Post, checked: list[tuple[bytes, str]], change: str
) -> None:
    client = researcher(f"files-{change.replace(' ', '-')}@example.com")
    data = word(change)
    address = upload(client, project(client), data)
    key = row(address).storage_key
    store.delete(key)
    if change == "content":
        store.write_once(key, data[:-1] + b"x")
    elif change == "size":
        store.write_once(key, data + b"x")
    post.deliver()
    shown = client.get(address).json()
    assert shown["status"] == "rejected"
    assert ("did not arrive" if change == "nothing sent" else "not the file") in shown["reason"]
    assert checked == [], "It never reaches the sandbox"
    assert mine(address) == set()
    refused = client.get(f"{address}/download")
    assert (refused.status_code, refused.json()["detail"]) == (409, shown["reason"])


def test_a_refused_file_is_deleted_and_can_be_sent_again(
    researcher: Researcher, post: Post, monkeypatch: pytest.MonkeyPatch, owner: Engine
) -> None:
    client = researcher("files-refused@example.com")
    at, data = project(client), pdf()
    answer(monkeypatch, "virus")
    address = upload(client, at, data, type="pdf")
    post.deliver()
    assert client.get(address).json()["reason"] == files.REASONS["virus"]
    assert mine(address) == set()
    again = client.post(at, json=about(data, type="pdf")).json()
    assert again["file"]["status"] == "waiting"
    assert not address.endswith(again["file"]["id"])
    with owner.connect() as c:
        query = "SELECT action FROM audit_events WHERE target_id = :i ORDER BY created_at, id"
        done = c.execute(text(query), {"i": address.split("/")[-1]}).scalars().all()
    assert done == ["file.asked", "file.sent", "file.refused"]


@pytest.mark.parametrize("error", [SandboxError("slow"), NoVirusList("old"), OSError()])
def test_our_own_fault_is_tried_again_and_never_blamed_on_the_file(
    researcher: Researcher,
    post: Post,
    monkeypatch: pytest.MonkeyPatch,
    owner: Engine,
    error: Exception,
) -> None:
    client = researcher(f"files-{type(error).__name__.lower()}@example.com")
    data = word()
    answer(monkeypatch, error)
    address = upload(client, project(client), data)
    for _ in range(3):
        post.deliver()
        later(owner, address, 1)
        jobs.sweep()
    assert client.get(address).json()["status"] == "scanning"
    assert client.get(f"{address}/download").status_code == 409
    assert store.read(row(address).storage_key, len(data)) == data
    checks = text("SELECT count(*) FROM jobs WHERE kind = 'file_check' AND input ->> 'file' = :i")
    for _ in range(3):
        client.post(f"{address}/complete")
        with owner.begin() as c:
            c.execute(
                text(
                    "UPDATE jobs SET status = 'failed', finished_at = now() "
                    "WHERE kind = 'file_check' AND status = 'queued' AND input ->> 'file' = :i"
                ),
                {"i": address.split("/")[-1]},
            )
            made = c.scalar(checks, {"i": address.split("/")[-1]})
        assert made == 2, "Asking again and again starts one new check, not three"
    post.waiting.clear()
    later(owner, address, 0.2)
    monkeypatch.setattr(files, "check_file", lambda data, type: None)  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    assert client.post(f"{address}/complete").status_code == 202
    post.deliver()
    assert client.get(address).json()["status"] == "clean"


class Killed(BaseException):
    """Stops the job as a killed worker would: nothing after it runs, and nothing is saved."""


@pytest.mark.parametrize("moment", ["check_file", "write_once", "_finish", "delete"])
@pytest.mark.parametrize("before", [True, False], ids=["before", "after"])
def test_a_worker_killed_half_way(
    researcher: Researcher,
    post: Post,
    monkeypatch: pytest.MonkeyPatch,
    owner: Engine,
    moment: str,
    before: bool,
) -> None:
    client = researcher(f"files-killed-{moment}-{before}@example.com".lower())
    data = word()
    address = upload(client, project(client), data)
    place: Any = files if hasattr(files, moment) else store
    real: Callable[..., Any] = getattr(place, moment)

    def dies(*args: Any) -> None:
        if not before:
            real(*args)
        raise Killed

    monkeypatch.setattr(place, moment, dies)
    with pytest.raises(Killed):
        post.deliver()
    monkeypatch.setattr(place, moment, real)
    later(owner, address, 0.5)
    jobs.sweep()
    post.deliver()
    assert client.get(address).json()["status"] == "clean"
    assert httpx.get(client.get(f"{address}/download").json()["url"]).content == data
    assert mine(address) == {row(address).storage_key}


def test_the_same_job_twice_changes_nothing(
    researcher: Researcher, post: Post, owner: Engine, checked: list[tuple[bytes, str]]
) -> None:
    client = researcher("files-job-twice@example.com")
    address = upload(client, project(client), word())
    assert client.post(f"{address}/complete").status_code == 202
    checks = {*post.waiting}
    post.deliver()
    first = row(address)
    with owner.begin() as c:
        c.execute(
            text(
                "UPDATE jobs SET status = 'queued', finished_at = NULL "
                "WHERE input ->> 'file' = :i AND kind = 'file_check'"
            ),
            {"i": address.split("/")[-1]},
        )
    for id in checks:
        jobs.run(id)
    again = row(address)
    assert (again.status, again.row_version) == ("clean", first.row_version)
    assert len(checked) == 1
    assert client.post(f"{address}/complete").json()["status"] == "clean"


def test_the_same_bytes_twice_give_the_same_file(researcher: Researcher, post: Post) -> None:
    client = researcher("files-same@example.com")
    at, data = project(client), word()
    first = client.post(at, json=about(data)).json()
    second = client.post(at, json=about(data, name="New name.docx")).json()
    assert first["file"]["id"] == second["file"]["id"]
    assert second["file"]["name"] == "New name.docx"
    address = upload(client, at, data)
    assert client.post(at, json=about(data)).json()["upload"] is None, "While it is checked"
    post.deliver()
    after = client.post(at, json=about(data)).json()
    assert (after["file"]["status"], after["upload"]) == ("clean", None)
    assert address.endswith(after["file"]["id"])
    other = client.post(project(client), json=about(data)).json()
    assert other["file"]["id"] != after["file"]["id"], "Another project shares nothing"


def test_a_second_request_at_the_same_moment_waits_for_the_first(
    researcher: Researcher, owner: Engine
) -> None:
    client = researcher("files-at-once@example.com")
    at, data = project(client), word()
    here, digest = UUID(at.split("/")[4]), sha256(data).digest()
    with owner.connect() as c:
        find = "SELECT id FROM users WHERE email = 'files-at-once@example.com'"
        user = c.execute(text(find)).scalar_one()
    with ThreadPoolExecutor(1) as pool:
        with transaction(user=user, project=here) as db:
            first, _ = files.ask(db, here, user, "a", "docx", len(data), digest)
            second = pool.submit(client.post, at, json=about(data))
            with pytest.raises(TimeoutError):
                second.result(timeout=1)
        got = second.result(timeout=20)
    assert (got.status_code, got.json()["file"]["id"]) == (200, str(first.id))


def test_an_abandoned_upload_is_cleaned(
    researcher: Researcher, post: Post, owner: Engine, browser: Browser
) -> None:
    client = researcher("files-abandoned@example.com")
    at, data = project(client), word()
    asked = client.post(at, json=about(data)).json()
    address = f"{at}/{asked['file']['id']}"
    httpx.put(asked["upload"]["url"], content=data)
    assert len(mine(address)) == 1

    def sweep() -> str:
        secret = {"x-schedule-secret": "a secret for tests only"}
        assert browser().post("/api/internal/sweep-jobs", headers=secret).status_code == 200
        post.deliver()
        return client.get(address).json()["status"]

    assert sweep() == "waiting"
    later(owner, address, 1.9)
    assert client.post(at, json=about(data)).json()["upload"], "A new link gives new time"
    later(owner, address, 0.2)
    assert sweep() == "waiting"
    later(owner, address, 2.1)
    assert sweep() == "rejected"
    assert mine(address) == set()
    assert "in time" in client.get(address).json()["reason"]


def test_a_file_sent_through_an_old_link_after_the_check_is_removed(
    researcher: Researcher, post: Post, owner: Engine
) -> None:
    client = researcher("files-late@example.com")
    at, data = project(client), word()
    url = client.post(at, json=about(data)).json()["upload"]["url"]
    address = upload(client, at, data)
    post.deliver()
    assert httpx.put(url, content=data).status_code == 200
    assert len(mine(address)) == 2
    later(owner, address, 2.1)
    jobs.sweep()
    post.deliver()
    assert mine(address) == {row(address).storage_key}
    assert client.get(address).json()["status"] == "clean"


def test_a_file_that_can_never_be_checked_is_given_up_after_a_day(
    researcher: Researcher, post: Post, owner: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = researcher("files-give-up@example.com")
    answer(monkeypatch, SandboxError())
    address = upload(client, project(client), word())
    post.deliver()
    later(owner, address, 3)
    jobs.sweep()
    post.deliver()
    assert client.get(address).json()["status"] == "scanning"
    later(owner, address, 22)
    jobs.sweep()
    post.deliver()
    shown = client.get(address).json()
    assert (shown["status"], shown["reason"]) == (
        "rejected",
        "We could not check this file. Send it again.",
    )
    assert mine(address) == set()


def test_a_file_given_up_while_it_is_checked_leaves_nothing(
    researcher: Researcher, post: Post, owner: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = researcher("files-race@example.com")
    address = upload(client, project(client), word())

    def slow(data: bytes, type: str) -> None:
        with owner.begin() as c:
            c.execute(
                text("UPDATE files SET status = 'rejected', reject_reason = 'x' WHERE id = :i"),
                {"i": address.split("/")[-1]},
            )

    monkeypatch.setattr(files, "check_file", slow)
    post.deliver()
    assert client.get(address).json()["status"] == "rejected"
    assert mine(address) == set()


def test_a_copy_kept_by_a_killed_worker_goes_if_the_file_is_then_refused(
    researcher: Researcher, post: Post, owner: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = researcher("files-kept@example.com")
    address = upload(client, project(client), word())
    real = files._finish  # pyright: ignore[reportPrivateUsage]

    def dies(*_: Any) -> None:
        raise Killed

    monkeypatch.setattr(files, "_finish", dies)
    with pytest.raises(Killed):
        post.deliver()
    monkeypatch.setattr(files, "_finish", real)
    answer(monkeypatch, "virus")
    later(owner, address, 0.5)
    jobs.sweep()
    post.deliver()
    assert client.get(address).json()["status"] == "rejected"
    assert mine(address) == set()


@pytest.mark.parametrize("step", ["complete", "finish", "tidy"])
def test_two_steps_on_one_file_wait_for_each_other(
    researcher: Researcher, post: Post, owner: Engine, step: str
) -> None:
    client = researcher(f"files-wait-{step}@example.com")
    at, data = project(client), word()
    asked = client.post(at, json=about(data)).json()
    address = f"{at}/{asked['file']['id']}"
    place, id = UUID(address.split("/")[4]), UUID(asked["file"]["id"])
    if step != "complete":
        httpx.put(asked["upload"]["url"], content=data)
        client.post(f"{address}/complete")
        post.waiting.clear()
    later(owner, address, 25)

    def act() -> object:
        if step == "complete":
            return client.post(f"{address}/complete").json()["status"]
        if step == "finish":
            return files._finish(place, id, f"files/{place}/{id}", None)  # pyright: ignore[reportPrivateUsage]
        jobs.sweep()
        post.deliver()
        return client.get(address).json()["status"]

    with ThreadPoolExecutor(1) as pool:
        with owner.begin() as c:
            c.execute(
                text("UPDATE files SET status = 'rejected', reject_reason = 'first' WHERE id = :i"),
                {"i": id},
            )
            second = pool.submit(act)
            with pytest.raises(TimeoutError):
                second.result(timeout=1.5)
        assert second.result(timeout=20) == "rejected"
    assert client.get(address).json()["reason"] == "first"


def test_asking_for_progress_sends_a_lost_job_again(
    researcher: Researcher, post: Post, owner: Engine
) -> None:
    client = researcher("files-lost@example.com")
    address = upload(client, project(client), word())
    post.waiting.clear()
    client.get(address)
    assert post.waiting == [], "Too new to be lost"
    later(owner, address, 0.1)
    assert client.get(address).json()["status"] == "scanning"
    assert client.get(address).json()["status"] == "scanning"
    assert len(post.waiting) == 1, "Once a minute at most"
    post.deliver()
    assert client.get(address).json()["status"] == "clean"


def test_limits_come_before_the_link(researcher: Researcher) -> None:
    client = researcher("files-limits@example.com")
    at, data = project(client), b"x"
    most = 50 * 1024 * 1024
    assert client.post(at, json=about(data, bytes=most + 1)).json()["type"] == "file_too_large"
    assert client.post(at, json=about(data, bytes=most + 1)).status_code == 413
    bodies = [about(data, bytes=most, sha256=f"{n:064x}") for n in range(10)]
    for body in bodies:
        assert client.post(at, json=body).status_code == 200
    full = client.post(at, json=about(data))
    assert (full.status_code, full.json()["type"]) == (429, "too_many_uploads")
    assert full.headers["retry-after"] == "600"
    assert client.post(at, json=bodies[0]).status_code == 200, "One it already knows is not new"
    assert client.post(project(client), json=about(data)).status_code == 200


def test_many_projects_do_not_give_more_files(
    researcher: Researcher, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(files, "MOST_A_DAY", 3)
    client, other = researcher("files-daily@example.com"), researcher("files-other@example.com")
    got = [client.post(project(client), json=about(b"x")).status_code for _ in range(4)]
    assert got == [200] * 3 + [429]
    assert other.post(project(other), json=about(b"x")).status_code == 200


@pytest.fixture
def own_count(monkeypatch: pytest.MonkeyPatch) -> None:
    """Everyone shares one count, so other tests would add to it."""
    mine_only, real = uuid4().hex, files.count

    def count(name: str, seconds: int, amount: int = 1) -> int:
        return real(f"{mine_only}:{name}", seconds, amount)

    monkeypatch.setattr(files, "count", count)


@pytest.mark.usefixtures("own_count")
def test_large_files_are_limited_for_a_person_and_for_everyone(
    researcher: Researcher, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(files, "MOST_BYTES_A_DAY", 100)
    people = [researcher(f"files-large-{n}@example.com") for n in range(26)]
    at = [project(p) for p in people]

    def ask(n: int, size: int, digest: int) -> int:
        body = about(b"x", bytes=size, sha256=f"{digest:064x}")
        return people[n].post(at[n], json=body).status_code

    assert [ask(0, 60, 1), ask(0, 60, 2)] == [200, 429]
    assert ask(0, 90, 1) == 200, "30 more for a file it already knows"
    assert ask(0, 101, 1) == 429, "A known file cannot grow past the limit either"
    assert [ask(n, 100, 1) for n in range(1, 25)] == [200] * 24, "Promises block nobody else"
    files.count("file_bytes", 86400, 2001)
    assert ask(25, 1, 1) == 503


@pytest.mark.usefixtures("own_count")
def test_what_arrives_counts_towards_everyones_limit(researcher: Researcher, post: Post) -> None:
    client, data = researcher("files-arrived@example.com"), word()
    upload(client, project(client), data)
    assert files.count("file_bytes", 86400, 0) == 0
    post.deliver()
    assert files.count("file_bytes", 86400, 0) == len(data)


@pytest.mark.parametrize(
    "change",
    [
        {"bytes": 0},
        {"bytes": -1},
        {"bytes": "5"},
        {"type": "exe"},
        {"sha256": "A" * 64},
        {"sha256": "a" * 63},
        {"sha256": "a" * 64 + "\n"},
        {"name": " "},
        {"name": "a" * 256},
        {"name": "a\x00.docx"},
        {"status": "clean"},
    ],
)
def test_a_wrong_request_is_refused(researcher: Researcher, change: dict[str, Any]) -> None:
    client = researcher(f"files-wrong-{uuid4().hex}@example.com")
    assert client.post(project(client), json=about(b"x", **change)).status_code == 422


def test_other_people_are_refused_everywhere(
    researcher: Researcher, browser: Browser, post: Post, owner: Engine
) -> None:
    amina, juma = researcher("files-amina@example.com"), researcher("files-juma@example.com")
    helper, visitor = researcher("files-helper@example.com"), browser()
    at, data = project(amina), word()
    address = upload(amina, at, data)
    post.deliver()
    with owner.begin() as c:
        c.execute(
            text(
                "INSERT INTO project_members (id, project_id, user_id, role) "
                "SELECT uuidv7(), :p, id, 'enumerator' FROM users WHERE email = :e"
            ),
            {"p": at.split("/")[4], "e": "files-helper@example.com"},
        )
    own = project(juma)
    calls = [
        ("POST", at, about(data)),
        ("GET", address, None),
        ("POST", f"{address}/complete", None),
        ("GET", f"{address}/download", None),
    ]
    for method, path, body in calls:
        assert amina.request(method, path, json=body).status_code in (200, 202), path
        assert juma.request(method, path, json=body).status_code == 404, path
        assert helper.request(method, path, json=body).status_code == 404, path
        assert visitor.request(method, path, json=body).status_code == 401, path
        if path != at:  # Through a project of their own.
            swapped = path.replace(at, own)
            assert juma.request(method, swapped, json=body).status_code == 404, swapped


def test_the_code_separates_projects_even_without_row_security(
    researcher: Researcher, owner: Engine
) -> None:
    """The database's owner ignores row security, so only the code's own filter is left."""
    client = researcher("files-layer@example.com")
    at = project(client)
    asked = client.post(at, json=about(word())).json()["file"]["id"]
    here, other = UUID(at.split("/")[4]), UUID(project(client).split("/")[4])
    with Session(owner) as db:
        assert files.get(db, here, UUID(asked)).project_id == here
        with pytest.raises(Problem, match="not_found"):
            files.get(db, other, UUID(asked))


HOSTILE = {
    "../../etc/passwd": "etcpasswd.docx",
    "..\\..\\evil.exe": "evil.exe.docx",
    'a"; filename="evil.exe': "a filename=evil.exe.docx",
    "a\r\nSet-Cookie: x=y": "aSet-Cookie x=y.docx",
    "gpj.\u202exe.docx": "gpj.xe.docx",
    "Utafiti wa maji - \u00e9lan.DOCX": "Utafiti wa maji - \u00e9lan.docx",
    "$(rm -rf /)`id`.docx": "$(rm -rf )`id`.docx",
    "...": "document.docx",
    "%2e%2e%2fa": "2e2e2fa.docx",
}


@pytest.mark.parametrize(("name", "expected"), HOSTILE.items())
def test_a_hostile_name_is_only_a_label(
    researcher: Researcher, post: Post, name: str, expected: str
) -> None:
    client = researcher(f"files-name-{uuid4().hex}@example.com")
    data = word()
    address = upload(client, project(client), data, name=name)
    key = row(address).storage_key
    assert UUID(key.removeprefix("waiting/")), "The key holds nothing of the name"
    post.deliver()
    assert row(address).storage_key == f"files/{address.split('/')[4]}/{address.split('/')[6]}"
    got = httpx.get(client.get(f"{address}/download").json()["url"])
    assert got.content == data
    assert "set-cookie" not in got.headers
    header = Message()
    header["content-disposition"] = got.headers["content-disposition"]
    assert header.get_content_disposition() == "attachment"
    assert unquote(got.headers["content-disposition"].split("UTF-8''")[1]) == expected


def test_a_permanent_file_is_never_replaced() -> None:
    store.write_once("files/fixed", b"one")
    store.write_once("files/fixed", b"one")
    with pytest.raises(store.StoreError):
        store.write_once("files/fixed", b"two")
    assert store.read("files/fixed", 10) == b"one"
    store.delete("files/fixed")


def test_no_name_or_link_reaches_the_logs(
    researcher: Researcher, post: Post, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO")
    client = researcher("files-logs@example.com")
    address = upload(client, project(client), word(), name="Private title.docx")
    post.deliver()
    client.get(f"{address}/download")
    # The test's own browser logs what it opens, so leave that out.
    ours = [r.getMessage() for r in caplog.records if not r.name.startswith("httpx")]
    assert ours
    assert not [line for line in ours if "Private" in line or "X-Amz" in line]
