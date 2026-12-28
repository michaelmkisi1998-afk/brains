"""Documents on a real database. The sandbox is replaced here, and is tested in
test_read_in_sandbox.py."""

from collections.abc import Callable
from io import BytesIO
from threading import Thread
from typing import Any
from uuid import UUID, uuid4

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError

from conftest import Post, Researcher
from core import files, jobs
from core.database import engine
from core.files_for_tests import word
from core.models import Job
from core.sandbox import SandboxError
from core.test_files import project, upload
from modules.documents import service
from modules.documents.importer import CannotRead
from modules.documents.schemas import (
    Block,
    DocumentContent,
    Figure,
    Heading,
    Paragraph,
    Run,
    Table,
)
from modules.documents.schemas import Section as ReadSection

pytestmark = [pytest.mark.database, pytest.mark.usefixtures("bucket")]


def para(words: str, **other: Any) -> Paragraph:
    return Paragraph(runs=[Run(text=words)], **other)


def picture() -> bytes:
    out = BytesIO()
    Image.new("RGB", (4, 3), "red").save(out, "PNG")
    return out.getvalue()


FOUND: list[Block] = [
    para("My title"),
    Heading(level=1, text="CHAPTER ONE", page=2),
    para("First words.", page=2),
    Heading(level=2, text="1.1 Background", page=2, unsure=True),
    para("Water is far."),
    para("The problem"),
    para("Wells are dry."),
    Figure(caption="A well", image=picture(), width_cm=5),
    Figure(caption="The same well", image=picture(), width_cm=6),
]
CONTENT = DocumentContent(
    sections=[ReadSection(part="body", blocks=FOUND)],
    pages=4,
    used_ocr=True,
    lost={"comment": 14},
    warnings=["Check the lists."],
)


@pytest.fixture(autouse=True)
def reads(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(files, "check_file", lambda *_: None)  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    answers(monkeypatch, CONTENT)


def answers(monkeypatch: pytest.MonkeyPatch, what: DocumentContent | Exception) -> None:
    def read(data: bytes, type: str) -> DocumentContent:
        if isinstance(what, Exception):
            raise what
        return what

    monkeypatch.setattr(service, "read", read)


def sent(client: TestClient, post: Post) -> tuple[str, str]:
    """The address of a project's documents, and the ID of a clean file."""
    at = project(client)
    file = upload(client, at, word()).split("/")[-1]
    post.deliver()
    return at.replace("/files", "/documents"), file


def body(file: str | None = None, **other: Any) -> dict[str, Any]:
    return {"kind": "proposal", "title": "Water", "file_id": file} | other


@pytest.fixture
def opened(researcher: Researcher, post: Post) -> tuple[TestClient, str]:
    """A document that was read, and the person who owns it."""
    client = researcher(f"doc-{uuid4().hex[:8]}@example.com")
    at, file = sent(client, post)
    made = client.post(at, json=body(file))
    assert (made.status_code, made.json()["parse_status"]) == (201, "queued")
    post.deliver()
    return client, f"{at}/{made.json()['id']}"


def lines(client: TestClient, at: str) -> list[dict[str, Any]]:
    return client.get(at).json()["sections"]


def names(client: TestClient, at: str) -> list[str]:
    return [s["heading"] for s in lines(client, at)]


def said(client: TestClient, at: str) -> list[list[str]]:
    """The words of every paragraph, for each section."""
    found = [client.get(f"{at}/sections/{s['id']}").json() for s in lines(client, at)]
    return [
        ["".join(r["text"] for r in b["runs"]) for b in s["blocks"] if b["kind"] == "paragraph"]
        for s in found
    ]


def match(section: dict[str, Any]) -> dict[str, str]:
    return {"If-Match": str(section["row_version"])}


def test_a_file_becomes_sections(opened: tuple[TestClient, str]) -> None:
    client, at = opened
    got = client.get(at).json()
    document = got["document"]
    assert (document["parse_status"], document["pages"], document["used_ocr"]) == (
        "parsed",
        4,
        True,
    )
    assert document["parse_warnings"] == {"lost": {"comment": 14}, "notes": ["Check the lists."]}
    assert [(s["heading"], s["level"], s["source_page"], s["unsure"]) for s in got["sections"]] == [
        ("", 1, 1, False),
        ("CHAPTER ONE", 1, 2, False),
        ("1.1 Background", 2, 2, True),
    ]
    assert said(client, at) == [
        ["My title"],
        ["First words."],
        ["Water is far.", "The problem", "Wells are dry."],
    ]
    last = client.get(f"{at}/sections/{got['sections'][2]['id']}").json()["blocks"]
    one, two = last[-2:]
    assert (one["caption"], two["caption"]) == ("A well", "The same well")
    assert one["picture"] == two["picture"], "One picture is kept once"
    shown = client.get(
        at.split("/documents")[0] + f"/pictures/{one['picture']}", follow_redirects=False
    )
    assert shown.status_code == 307
    assert httpx.get(shown.headers["location"]).content == picture()


def test_the_same_file_twice_gives_one_document(researcher: Researcher, post: Post) -> None:
    client = researcher("doc-twice@example.com")
    at, file = sent(client, post)
    first, second = (client.post(at, json=body(file)).json()["id"] for _ in range(2))
    assert first == second
    jobs_waiting = [*post.waiting]
    post.deliver()
    assert len(lines(client, f"{at}/{first}")) == 3
    assert client.post(at, json=body(file)).json()["parse_status"] == "parsed"
    for job in jobs_waiting:
        jobs.run(job)
    assert len(lines(client, f"{at}/{first}")) == 3
    assert len(client.get(at).json()["items"]) == 1


def test_two_workers_on_one_file_save_it_once(
    researcher: Researcher, post: Post, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = researcher("doc-two-workers@example.com")
    at, file = sent(client, post)
    id = client.post(at, json=body(file)).json()["id"]
    place = UUID(at.split("/")[4])
    seen: list[str] = []

    def read(data: bytes, type: str) -> DocumentContent:
        seen.append(type)
        if len(seen) == 1:  # A second worker starts and finishes while the first is reading.
            service._read(Job(project_id=place, input={"document": id}, attempts=1, max_attempts=3))  # pyright: ignore[reportPrivateUsage]
        return CONTENT

    monkeypatch.setattr(service, "read", read)
    post.deliver()
    assert seen == ["docx", "docx"]
    assert names(client, f"{at}/{id}") == ["", "CHAPTER ONE", "1.1 Background"]
    assert len(client.get(f"{at}/{id}/versions").json()["items"]) == 1


def test_wide_pages_and_front_pages_are_remembered(
    researcher: Researcher, post: Post, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = researcher("doc-wide@example.com")
    at, file = sent(client, post)
    front = ReadSection(part="front", blocks=[Heading(level=1, text="ABSTRACT"), para("Short.")])
    wide = ReadSection(part="body", sideways=True, blocks=[para("A wide table")])
    chapter = ReadSection(part="body", blocks=[Heading(level=1, text="ONE"), para("Text")])
    answers(monkeypatch, DocumentContent(sections=[front, chapter, wide]))
    id = client.post(at, json=body(file)).json()["id"]
    post.deliver()
    rows = lines(client, f"{at}/{id}")
    assert [(r["heading"], r["part"]) for r in rows] == [("ABSTRACT", "front"), ("ONE", "body")]
    blocks = client.get(f"{at}/{id}/sections/{rows[1]['id']}").json()["blocks"]
    assert [b["sideways"] for b in blocks] == [False, True]


def test_an_upload_is_not_a_picture(researcher: Researcher, post: Post) -> None:
    client = researcher("doc-not-picture@example.com")
    at, file = sent(client, post)
    place = at.replace("/documents", "/pictures")
    assert client.get(f"{place}/{file}", follow_redirects=False).status_code == 404


def test_a_file_that_is_not_clean_is_not_read(researcher: Researcher, post: Post) -> None:
    client = researcher("doc-unclean@example.com")
    at = project(client)
    file = upload(client, at, word()).split("/")[-1]
    documents = at.replace("/files", "/documents")
    assert client.post(documents, json=body(file)).status_code == 409
    assert client.post(documents, json=body(str(uuid4()))).status_code == 404


def test_a_file_that_cannot_be_read_says_why(
    researcher: Researcher, post: Post, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = researcher("doc-broken@example.com")
    at, file = sent(client, post)
    answers(monkeypatch, CannotRead("empty"))
    id = client.post(at, json=body(file)).json()["id"]
    post.deliver()
    document = client.get(f"{at}/{id}").json()["document"]
    assert document["parse_status"] == "failed"
    assert document["parse_error"] == "No words, tables or pictures were found in this file."
    assert client.post(f"{at}/{id}/versions", json={}).status_code == 409
    answers(monkeypatch, CONTENT)
    again = client.post(at, json=body(file)).json()
    assert (again["id"], again["parse_status"]) == (id, "queued")
    post.deliver()
    assert client.get(f"{at}/{id}").json()["document"]["parse_status"] == "parsed"


def test_a_sandbox_that_keeps_failing_ends_with_an_answer(
    researcher: Researcher, post: Post, owner: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = researcher("doc-sandbox@example.com")
    at, file = sent(client, post)
    answers(monkeypatch, SandboxError())
    id = client.post(at, json=body(file)).json()["id"]
    for _ in range(3):
        assert client.get(f"{at}/{id}").json()["document"]["parse_status"] == "queued"
        with owner.begin() as c:
            c.execute(text("UPDATE jobs SET not_before = NULL"))
        post.deliver()
        post.waiting += _waiting(owner)
    document = client.get(f"{at}/{id}").json()["document"]
    assert (document["parse_status"], document["parse_error"]) == ("failed", service.NOT_READ)


def _waiting(owner: Engine) -> list[UUID]:
    with owner.begin() as c:
        query = "SELECT id FROM jobs WHERE status = 'queued' AND kind = 'document_read'"
        return list(c.scalars(text(query)))


def test_a_reader_that_was_stopped_for_good_is_noticed(
    researcher: Researcher, post: Post, owner: Engine
) -> None:
    client = researcher("doc-stopped@example.com")
    at, file = sent(client, post)
    id = client.post(at, json=body(file)).json()["id"]
    post.waiting.clear()
    with owner.begin() as c:
        c.execute(
            text(
                "UPDATE jobs SET status = 'failed', finished_at = now() "
                "WHERE kind = 'document_read'"
            )
        )
    assert client.get(f"{at}/{id}").json()["document"]["parse_status"] == "failed"


def test_text_is_saved_and_a_second_tab_cannot_replace_it(opened: tuple[TestClient, str]) -> None:
    client, at = opened
    one = lines(client, at)[1]
    place = f"{at}/sections/{one['id']}"
    table = Table(rows=[[{"text": "a"}, {"text": "b"}]], columns=2).model_dump(mode="json")  # pyright: ignore[reportArgumentType]
    new: dict[str, Any] = {"heading": "CHAPTER 1", "level": 1}
    new["blocks"] = [para("From tab one.").model_dump(mode="json"), table]
    saved = client.put(place, json=new, headers=match(one))
    assert saved.status_code == 200
    assert saved.json()["row_version"] > one["row_version"]
    late = client.put(place, json=new | {"heading": "From tab two"}, headers=match(one))
    assert (late.status_code, late.json()["type"]) == (412, "changed_elsewhere")
    now = client.get(place).json()
    assert (now["heading"], now["blocks"][1]["rows"][0][1]["text"]) == ("CHAPTER 1", "b")
    assert client.put(place, json=new, headers=match(now)).status_code == 200
    assert client.put(place, json=new).status_code == 422, "The version is needed"


@pytest.mark.parametrize(
    "change",
    [
        {"heading": ""},
        {"level": 7},
        {"blocks": [{"kind": "heading", "level": 1, "text": "x"}]},
        {"blocks": [{"kind": "figure", "picture": str(uuid4()), "width_cm": 5}]},
        {"blocks": [{"kind": "paragraph", "runs": [{"text": "a\x00b"}]}]},
        {"blocks": [{"kind": "table", "rows": [[{"text": "a"}]], "columns": 2, "x": 1}]},
    ],
)
def test_text_that_cannot_be_right_is_refused(
    opened: tuple[TestClient, str], change: dict[str, Any]
) -> None:
    client, at = opened
    one = lines(client, at)[1]
    new: dict[str, Any] = {"heading": "CHAPTER ONE", "level": 1, "blocks": []}
    new |= change
    got = client.put(f"{at}/sections/{one['id']}", json=new, headers=match(one))
    assert got.status_code == 422
    assert said(client, at)[1] == ["First words."]


def test_what_was_read_can_be_corrected(opened: tuple[TestClient, str]) -> None:
    client, at = opened
    last = lines(client, at)[2]
    place = f"{at}/sections/{last['id']}"
    # A paragraph was a heading.
    got = client.post(f"{place}/split", json={"at": 1, "level": 2}, headers=match(last))
    assert [s["heading"] for s in got.json()] == [
        "",
        "CHAPTER ONE",
        "1.1 Background",
        "The problem",
    ]
    assert said(client, at)[2:] == [["Water is far."], ["Wells are dry."]]
    # A heading was a paragraph.
    last = got.json()[2]
    got = client.post(f"{place}/join", headers=match(last))
    assert [s["heading"] for s in got.json()] == ["", "CHAPTER ONE", "The problem"]
    assert said(client, at)[1] == ["First words.", "1.1 Background", "Water is far."]
    # A heading in the wrong place.
    moved = got.json()[2]
    place = f"{at}/sections/{moved['id']}"
    got = client.post(f"{place}/move", json={"after": None}, headers=match(moved))
    assert [s["heading"] for s in got.json()] == ["The problem", "", "CHAPTER ONE"]
    assert names(client, at) == ["The problem", "", "CHAPTER ONE"]


def test_corrections_that_make_no_sense_are_refused(opened: tuple[TestClient, str]) -> None:
    client, at = opened
    first, _, last = lines(client, at)
    place = f"{at}/sections/{last['id']}"
    for n in (3, 5, 99):  # Two pictures, and nothing.
        got = client.post(f"{place}/split", json={"at": n, "level": 2}, headers=match(last))
        assert got.status_code == 422
    joined = client.post(f"{at}/sections/{first['id']}/join", headers=match(first))
    assert joined.status_code == 409
    old = {"If-Match": "99"}
    for way, sent in (
        ("split", {"at": 0, "level": 1}),
        ("join", None),
        ("move", {}),
        ("looks-right", None),
    ):
        assert client.post(f"{place}/{way}", json=sent, headers=old).status_code == 412, way
    assert client.delete(place, headers=old).status_code == 412
    assert (
        client.post(f"{place}/move", json={"after": last["id"]}, headers=match(last)).status_code
        == 404
    )
    assert names(client, at) == ["", "CHAPTER ONE", "1.1 Background"]


def test_checking_ends_the_doubt_and_saves_a_version(opened: tuple[TestClient, str]) -> None:
    client, at = opened
    last = lines(client, at)[2]
    got = client.post(f"{at}/sections/{last['id']}/looks-right", headers=match(last))
    assert got.json()["unsure"] is False
    first, second = (client.post(f"{at}/confirm").json()["confirmed_at"] for _ in range(2))
    assert first
    assert first == second
    labels = [v["label"] for v in client.get(f"{at}/versions").json()["items"]]
    assert labels == ["Checked after the upload", "As uploaded"]


def test_a_new_heading_ends_the_doubt_too(opened: tuple[TestClient, str]) -> None:
    client, at = opened
    last = lines(client, at)[2]
    new: dict[str, Any] = {"heading": last["heading"], "level": 3, "blocks": []}
    place = f"{at}/sections/{last['id']}"
    same = client.put(place, json=new, headers=match(last)).json()
    assert same["unsure"] is True
    new["heading"] = "1.1 The background"
    assert client.put(place, json=new, headers=match(same)).json()["unsure"] is False


def test_any_version_can_be_brought_back(opened: tuple[TestClient, str], owner: Engine) -> None:
    client, at = opened
    before = (names(client, at), said(client, at))
    old = client.get(f"{at}/versions").json()["items"][-1]
    one, last = lines(client, at)[1:]
    new: dict[str, Any] = {"heading": "CHANGED", "level": 1, "blocks": []}
    client.put(f"{at}/sections/{one['id']}", json=new, headers=match(one))
    added = client.post(f"{at}/sections", json={"heading": "NEW", "after": one["id"]})
    assert added.status_code == 201
    assert names(client, at) == ["", "CHANGED", "NEW", "1.1 Background"]
    last = lines(client, at)[3]
    left = client.delete(f"{at}/sections/{last['id']}", headers=match(last)).json()
    assert [s["heading"] for s in left] == ["", "CHANGED", "NEW"]
    changed = (names(client, at), said(client, at))

    seen = client.get(f"{at}/versions/{old['id']}").json()
    assert [s["heading"] for s in seen["sections"]] == before[0]
    assert client.post(f"{at}/versions/{old['id']}/bring-back").status_code == 201
    assert (names(client, at), said(client, at)) == before
    # Going back can itself be undone.
    items = client.get(f"{at}/versions").json()["items"]
    assert [v["number"] for v in items] == [4, 3, 2, 1]
    safety = next(v for v in items if v["label"] == "Before version 1 was brought back")
    client.post(f"{at}/versions/{safety['id']}/bring-back")
    assert (names(client, at), said(client, at)) == changed


def test_a_section_that_did_not_change_is_not_copied(
    opened: tuple[TestClient, str], owner: Engine
) -> None:
    client, at = opened

    def copies() -> int:
        query = (
            "SELECT count(*) FROM section_versions v JOIN document_sections s "
            "ON s.id = v.section_id WHERE s.document_id = :d"
        )
        with owner.begin() as c:
            return c.scalar(text(query), {"d": at.split("/")[-1]}) or 0

    assert copies() == 3
    client.post(f"{at}/versions", json={"label": "Same"})
    assert copies() == 3
    one = lines(client, at)[1]
    new: dict[str, Any] = {"heading": "CHANGED", "level": 1, "blocks": []}
    client.put(f"{at}/sections/{one['id']}", json=new, headers=match(one))
    client.post(f"{at}/versions", json={})
    assert copies() == 4


def test_an_empty_document_can_be_started_and_written(researcher: Researcher) -> None:
    client = researcher("doc-new@example.com")
    at = project(client).replace("/files", "/documents")
    id = client.post(at, json=body()).json()["id"]
    assert client.post(f"{at}/{id}/sections", json={"heading": "One"}).status_code == 201
    assert client.post(f"{at}/{id}/sections", json={"heading": "Zero"}).status_code == 201
    assert names(client, f"{at}/{id}") == ["Zero", "One"]


def test_other_people_and_other_projects_see_nothing(
    opened: tuple[TestClient, str], researcher: Researcher, post: Post
) -> None:
    client, at = opened
    document, section = at.split("/")[-1], lines(client, at)[1]
    shown = client.get(f"{at}/sections/{lines(client, at)[2]['id']}").json()
    image = shown["blocks"][-1]["picture"]
    version = client.get(f"{at}/versions").json()["items"][0]["id"]
    juma = researcher("doc-juma@example.com")
    for person in (juma, client):
        own = project(person).replace("/files", "")
        assert person.get(f"{own}/documents").json()["items"] == []
        assert person.get(f"{own}/pictures/{image}").status_code == 404
        there = f"{own}/documents/{document}"
        for place in ("", f"/sections/{section['id']}", "/versions", f"/versions/{version}"):
            assert person.get(there + place).status_code == 404, place
        for place in ("/confirm", "/versions", f"/versions/{version}/bring-back"):
            assert person.post(there + place, json={}).status_code == 404, place
        mine = person.post(f"{own}/documents", json=body()).json()["id"]
        text_: dict[str, Any] = {"heading": "x", "level": 1, "blocks": [shown["blocks"][-1]]}
        added = person.post(f"{own}/documents/{mine}/sections", json={"heading": "x"}).json()
        place = f"{own}/documents/{mine}/sections"
        got = person.put(f"{place}/{added['id']}", json=text_, headers=match(added))
        assert got.json()["type"] == "unknown_picture"
        assert (
            person.put(f"{place}/{section['id']}", json=text_, headers=match(section)).status_code
            == 404
        )
        assert (
            person.post(f"{place}", json={"heading": "x", "after": section["id"]}).status_code
            == 404
        )


def test_a_saved_version_cannot_change(opened: tuple[TestClient, str], owner: Engine) -> None:
    _, at = opened
    place = at.split("/")[4]
    with engine().connect() as c:
        for change in (
            "UPDATE section_versions SET heading = 'x'",
            "DELETE FROM document_versions",
            "DELETE FROM documents",
        ):
            with c.begin():
                c.execute(text("SELECT set_config('app.project_id', :p, true)"), {"p": place})
                with pytest.raises(DBAPIError, match="permission denied"):
                    c.execute(text(change))
    with owner.connect() as c, pytest.raises(DBAPIError, match="is final"):
        c.execute(
            text("UPDATE section_versions SET heading = 'x' WHERE project_id = :p"), {"p": place}
        )


def write(
    client: TestClient, at: str, section: dict[str, Any], blocks: list[Any]
) -> httpx.Response:
    text = {"heading": section["heading"], "level": 1, "blocks": blocks}
    return client.put(f"{at}/sections/{section['id']}", json=text, headers=match(section))


def started(client: TestClient) -> tuple[str, dict[str, Any], dict[str, Any]]:
    """An empty document with two sections."""
    at = project(client).replace("/files", "/documents")
    at = f"{at}/{client.post(at, json=body()).json()['id']}"
    first = client.post(f"{at}/sections", json={"heading": "A"}).json()
    second = client.post(f"{at}/sections", json={"heading": "B", "after": first["id"]}).json()
    return at, client.get(f"{at}/sections/{first['id']}").json(), second


def plain(words: str) -> list[dict[str, Any]]:
    return [{"kind": "paragraph", "runs": [{"text": words}]}]


@pytest.mark.parametrize("what", ["join", "split", "bring-back"])
def test_text_that_arrives_during_another_change_is_never_lost(
    what: str, researcher: Researcher, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The autosave comes when the other request has read the old text but not yet moved it."""
    client = researcher(f"race-{what}@example.com")
    at, first, second = started(client)
    assert write(client, at, first, plain("Old one") + plain("Old two")).status_code == 200
    version = client.post(f"{at}/versions", json={}).json()
    first = client.get(f"{at}/sections/{first['id']}").json()
    answers: list[int] = []
    typing = Thread(
        target=lambda: answers.append(write(client, at, first, plain("NEW")).status_code)
    )

    def then_type(real: Callable[..., Any]) -> Callable[..., Any]:
        def wrapped(*args: Any, **more: Any) -> Any:
            result = real(*args, **more)
            if not typing.ident:
                typing.start()
                typing.join(1.5)  # Long enough to be saved, if nothing makes it wait.
            return result

        return wrapped

    if what == "bring-back":
        monkeypatch.setattr(service, "_save", then_type(service._save))  # pyright: ignore[reportPrivateUsage]
        done = client.post(f"{at}/versions/{version['id']}/bring-back")
    else:
        monkeypatch.setattr(service, "section", then_type(service.section))
        if what == "join":
            done = client.post(f"{at}/sections/{second['id']}/join", headers=match(second))
        else:
            cut = {"at": 1, "level": 2}
            done = client.post(f"{at}/sections/{first['id']}/split", json=cut, headers=match(first))
    typing.join()
    assert done.status_code in (200, 201), done.text
    now = " ".join(w for part in said(client, at) for w in part)
    # Either it is there, or the browser was told that it was not saved and still has it.
    assert ("NEW" in now) == (answers == [200])


def test_saving_a_version_does_not_disturb_someone_who_is_typing(researcher: Researcher) -> None:
    client = researcher("doc-calm@example.com")
    at, first, _ = started(client)
    saved = write(client, at, first, plain("One")).json()
    assert client.post(f"{at}/versions", json={"label": "Now"}).status_code == 201
    assert write(client, at, saved, plain("One two")).status_code == 200
    assert write(client, at, saved, plain("Late")).status_code == 412


def test_the_same_request_twice_makes_one(researcher: Researcher) -> None:
    client = researcher("doc-key@example.com")
    at = project(client).replace("/files", "/documents")
    key = {"Idempotency-Key": "one"}
    made = [client.post(at, json=body(), headers=key).json()["id"] for _ in range(2)]
    assert made[0] == made[1]
    assert len(client.get(at).json()["items"]) == 1
    new = [
        client.post(f"{at}/{made[0]}/sections", json={"heading": "A"}, headers=key).json()["id"]
        for _ in range(2)
    ]
    assert new[0] == new[1]
    assert names(client, f"{at}/{made[0]}") == ["A"]


def test_a_document_can_get_another_name_and_kind(researcher: Researcher) -> None:
    client, other = researcher("doc-name@example.com"), researcher("doc-name-b@example.com")
    at, _, _ = started(client)
    changed = client.patch(at, json={"title": "Maji"}).json()
    assert (changed["title"], changed["kind"]) == ("Maji", "proposal")
    changed = client.patch(at, json={"kind": "dissertation"}).json()
    assert (changed["title"], changed["kind"]) == ("Maji", "dissertation")
    assert client.patch(at, json={"title": " "}).status_code == 422
    assert other.patch(at, json={"title": "Mine"}).status_code == 404


def test_a_project_lists_its_uploads(researcher: Researcher, post: Post) -> None:
    client, other = researcher("doc-files@example.com"), researcher("doc-files-b@example.com")
    at, file = sent(client, post)
    files_at = at.replace("/documents", "/files")
    assert [f["id"] for f in client.get(files_at).json()["items"]] == [file]
    assert other.get(files_at).status_code == 404


def test_nothing_grows_without_an_end(
    researcher: Researcher, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = researcher("doc-large@example.com")
    at, first, second = started(client)
    assert write(client, at, first, plain("x" * 500_000)).status_code == 200
    assert write(client, at, second, plain("y" * 500_000)).status_code == 200
    second = client.get(f"{at}/sections/{second['id']}").json()
    joined = client.post(f"{at}/sections/{second['id']}/join", headers=match(second))
    assert (joined.status_code, joined.json()["type"]) == (409, "section_too_long")
    assert names(client, at) == ["A", "B"]

    monkeypatch.setattr(service, "MOST_DOCUMENT", 600_000)
    refused = write(client, at, second, plain("z" * 200_000))
    assert (refused.status_code, refused.json()["type"]) == (409, "document_too_long")
    assert write(client, at, second, plain("z" * 50_000)).status_code == 200

    saved = [client.post(f"{at}/versions", json={}).json()["number"] for _ in range(3)]
    assert len(set(saved)) == 1, "Nothing changed, so there is nothing to save again"
    named = client.post(f"{at}/versions", json={"label": "For my supervisor"}).json()
    assert named["number"] == saved[0] + 1

    monkeypatch.setattr(service, "count", lambda *_: 10_000)  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    assert client.post(f"{at}/versions", json={"label": "Again"}).status_code == 429
    assert client.post(at.rsplit("/", 1)[0], json=body()).status_code == 429


def test_strange_letters_never_break_anything(researcher: Researcher) -> None:
    client = researcher("doc-letters@example.com")
    at, first, _ = started(client)
    raw = '{"heading": "A", "level": 1, "blocks": [%s]}'
    raw %= '{"kind": "paragraph", "runs": [{"text": "%s"}]%s}'
    where = f"{at}/sections/{first['id']}"
    headers = match(first) | {"content-type": "application/json"}
    for words, more in (("\\ud800", ""), ("\\u0000", ""), ("a", f', "page": {2**40}')):
        assert client.put(where, content=raw % (words, more), headers=headers).status_code == 422
    # Word's line break becomes a line break, and what nobody can see is left out.
    assert client.put(where, content=raw % ("a\\u000bb\\u0001c", ""), headers=headers).is_success
    assert said(client, at)[0] == ["a\nbc"]
