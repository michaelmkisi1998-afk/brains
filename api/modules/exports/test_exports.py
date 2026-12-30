"""Exports on a real database. The sandbox is replaced here, except in the last test."""

import re
import time
from collections.abc import Callable
from io import BytesIO
from typing import Any
from uuid import uuid4

import httpx2 as httpx
import pytest
from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import DBAPIError

from conftest import APP_SERVER, NAME, Browser, Post, Researcher
from core.models import Job
from core.sandbox import SandboxError
from core.test_files import project
from modules.documents.schemas import (
    Block,
    Cell,
    Contents,
    DocumentContent,
    Figure,
    Heading,
    Paragraph,
    Run,
    SavedFigure,
    Section,
    Table,
)
from modules.exports import response, service
from modules.exports.render import Export
from modules.rule_pack.schemas import FormatRules


def database(test: Callable[..., None]) -> Callable[..., None]:
    """For tests that need the database and the file store. The others run without any service."""
    return pytest.mark.database(pytest.mark.usefixtures("bucket")(test))


Seen = list[tuple[DocumentContent, FormatRules]]


@pytest.fixture
def seen(monkeypatch: pytest.MonkeyPatch) -> Seen:
    """What was asked of the sandbox."""
    calls: Seen = []

    def export(content: DocumentContent, rules: FormatRules) -> Export:
        calls.append((content, rules))
        return Export(b"a word file", b"%PDF-a pdf", {}, {}, ["i", "1"], 1)

    page = '{"width": 595.3, "height": 841.9, "lines": [], "pictures": []}'
    measured = f'{{"pages": [{page}, {page}]}}'.encode()
    monkeypatch.setattr(service, "export", export)
    monkeypatch.setattr(response, "export", lambda *a: export(*a[:2]))  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    monkeypatch.setattr(service, "measure_pdf", lambda _: measured)  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    monkeypatch.setattr(service, "count", lambda *_: 1)  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    return calls


def written(client: TestClient, kind: str = "proposal") -> tuple[str, str, str]:
    """A project, a document in it with one chapter, and that chapter."""
    at = project(client).removesuffix("/files")
    made = client.post(f"{at}/documents", json={"kind": kind, "title": "Maji safi / 2026"})
    document = f"{at}/documents/{made.json()['id']}"
    new = {"heading": "CHAPTER ONE", "level": 1, "after": None}
    section = client.post(f"{document}/sections", json=new).json()
    change(client, f"{document}/sections/{section['id']}", "Water is far.")
    return at, document, f"{document}/sections/{section['id']}"


def change(client: TestClient, section: str, words: str) -> None:
    now = client.get(section).json()
    blocks = [{"kind": "paragraph", "runs": [{"text": words}]}]
    body = {"heading": now["heading"], "level": 1, "blocks": blocks}
    done = client.put(section, json=body, headers={"If-Match": str(now["row_version"])})
    assert done.status_code == 200, done.text


def ask(client: TestClient, document: str) -> dict[str, Any]:
    made = client.post(f"{document}/exports")
    assert made.status_code == 202, made.text
    return made.json()


@database
def test_a_document_becomes_two_files(researcher: Researcher, post: Post, seen: Seen) -> None:
    client = researcher("export-one@example.com")
    at, document, section = written(client)
    made = ask(client, document)
    assert (made["status"], made["checks"]) == ("preparing", [])
    mine = f"{at}/exports/{made['id']}"
    assert client.get(f"{mine}/pdf").status_code == 409
    post.deliver()
    shown = client.get(mine).json()
    assert (shown["status"], shown["pages"], shown["version"]) == ("ready", 2, made["version"])
    checks = {c["rule"]: c["ok"] for c in shown["checks"]}
    assert checks["paper"] is True
    assert checks["most_pages"] is True
    for type, start in (("docx", b"a word file"), ("pdf", b"%PDF-a pdf")):
        link = client.get(f"{mine}/{type}").json()["url"]
        got = httpx.get(link)
        assert got.content == start
        assert "Maji%20safi" in got.headers["content-disposition"]
        assert got.headers["content-disposition"].endswith(f".{type}")
    assert client.get(f"{mine}/exe").status_code == 422
    content = seen[0][0]
    assert content.sections[0].blocks[0] == Heading(level=1, text="CHAPTER ONE")

    # Later changes do not reach an export that was already made.
    change(client, section, "Water is near.")
    assert ask(client, document)["version"] == made["version"] + 1
    listed = client.get(f"{document}/exports").json()["items"]
    assert [e["status"] for e in listed] == ["preparing", "ready"]


@database
def test_asking_twice_makes_one(researcher: Researcher, post: Post, seen: Seen) -> None:
    client = researcher("export-twice@example.com")
    _, document, _ = written(client)
    first, second = ask(client, document), ask(client, document)
    assert first["id"] == second["id"]
    post.deliver()
    # The same text again: a new export of the same version, and the files are not kept twice.
    third = ask(client, document)
    assert (third["id"] == first["id"], third["version"]) == (False, first["version"])
    post.deliver()
    assert len(seen) == 2
    assert len(client.get(f"{document}/exports").json()["items"]) == 2


@database
def test_the_rules_of_the_school_are_used(researcher: Researcher, post: Post, seen: Seen) -> None:
    client = researcher("export-school@example.com")
    at, document, _ = written(client, "dissertation")
    schools = client.get("/api/v1/schools").json()["items"]
    saut = next(s["id"] for s in schools if s["short_name"] == "SAUT")
    client.put(f"{at}/rules/school", json={"school_id": saut})
    client.put(f"{at}/rules/own/margin_left_cm", json={"value": 5})
    ask(client, document)
    # Changed after it was asked for, so it belongs to the next one.
    client.put(f"{at}/rules/own/margin_left_cm", json={"value": 6})
    post.deliver()
    assert (seen[0][1].line_spacing, seen[0][1].margin_left_cm) == (2.0, 5.0)


@database
def test_a_chapter_has_no_page_limit(researcher: Researcher, post: Post, seen: Seen) -> None:
    client = researcher("export-chapter@example.com")
    at, document, _ = written(client, "chapter_set")
    assert client.put(f"{at}/rules/own/most_pages", json={"value": 1}).status_code == 200
    made = ask(client, document)
    post.deliver()
    rules = {c["rule"] for c in client.get(f"{at}/exports/{made['id']}").json()["checks"]}
    assert "paper" in rules
    assert "most_pages" not in rules


@database
def test_a_failure_is_told_and_can_be_tried_again(
    researcher: Researcher, post: Post, seen: Seen, monkeypatch: pytest.MonkeyPatch, owner: Engine
) -> None:
    client = researcher("export-fails@example.com")
    at, document, _ = written(client)
    works = service.export

    def breaks(*_: object) -> Export:
        raise SandboxError("no")

    monkeypatch.setattr(service, "export", breaks)
    made = ask(client, document)
    for _ in range(3):
        with owner.begin() as c:
            c.execute(text("UPDATE jobs SET not_before = NULL WHERE kind = 'document_export'"))
        post.deliver()
        with owner.connect() as c:
            ids = c.execute(text("SELECT id FROM jobs WHERE status = 'queued'")).scalars()
            post.waiting += [i for i in ids if i not in post.waiting]
    # The list only reads, so it shows what the job itself wrote.
    assert client.get(f"{document}/exports").json()["items"][0]["status"] == "failed"
    shown = client.get(f"{at}/exports/{made['id']}").json()
    assert (shown["status"], shown["error"]) == ("failed", service.NOT_MADE)
    assert client.get(f"{at}/exports/{made['id']}/docx").json()["detail"] == service.NOT_MADE
    monkeypatch.setattr(service, "export", works)
    again = ask(client, document)
    assert again["id"] != made["id"]
    post.deliver()
    assert client.get(f"{at}/exports/{again['id']}").json()["status"] == "ready"


@database
def test_an_empty_document_says_so(researcher: Researcher, post: Post, seen: Seen) -> None:
    client = researcher("export-empty@example.com")
    at = project(client).removesuffix("/files")
    body = {"kind": "proposal", "title": "Empty"}
    id = client.post(f"{at}/documents", json=body).json()["id"]
    made = ask(client, f"{at}/documents/{id}")
    post.deliver()
    shown = client.get(f"{at}/exports/{made['id']}").json()
    assert (shown["status"], "empty" in shown["error"]) == ("failed", True)
    assert seen == []


@database
def test_there_is_a_daily_limit(
    researcher: Researcher, seen: Seen, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = researcher("export-many@example.com")
    _, document, _ = written(client)
    monkeypatch.setattr(service, "count", lambda *_: service.MOST_A_DAY + 1)  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    refused = client.post(f"{document}/exports")
    assert (refused.status_code, refused.headers["retry-after"]) == (429, "86400")


@database
def test_other_people_are_kept_out(
    researcher: Researcher, browser: Browser, post: Post, seen: Seen
) -> None:
    mine, other = researcher("export-a@example.com"), researcher("export-b@example.com")
    at, document, _ = written(mine)
    made = ask(mine, document)
    post.deliver()
    theirs, their_document, _ = written(other)
    for client, status in ((other, 404), (browser(), 401)):
        for path in (f"{at}/exports/{made['id']}", f"{at}/exports/{made['id']}/pdf"):
            assert client.get(path).status_code == status
        assert client.get(f"{document}/exports").status_code == status
        assert client.post(f"{document}/exports").status_code == status
    # Through their own project, with the ID of mine.
    assert other.get(f"{theirs}/exports/{made['id']}").status_code == 404
    assert other.get(f"{theirs}/exports/{made['id']}/pdf").status_code == 404
    swapped = f"{theirs}/documents/{document.split('/')[-1]}/exports"
    assert other.get(swapped).status_code == 404
    assert other.post(swapped).status_code == 404
    assert other.get(f"{their_document}/exports").json()["items"] == []


@database
def test_the_database_guards_a_finished_export(
    researcher: Researcher, post: Post, seen: Seen, owner: Engine
) -> None:
    client = researcher("export-frozen@example.com")
    at, document, _ = written(client)
    made = ask(client, document)
    post.deliver()
    app = create_engine(f"{APP_SERVER}/{NAME}")
    inside = text("SELECT set_config('app.project_id', :id, true)")
    count = text("SELECT (SELECT count(*) FROM export_packages), count(*) FROM export_artifacts")
    with app.begin() as c:
        assert tuple(c.execute(count).one()) == (0, 0)
    with app.begin() as c:
        c.execute(inside, {"id": at.split("/")[-1]})
        assert tuple(c.execute(count).one()) == (1, 2)
    for change in (
        "UPDATE export_packages SET status = 'failed', error = 'x'",
        "UPDATE export_packages SET rule_check = '{}'",
        "UPDATE export_artifacts SET path = 'x'",
        "DELETE FROM export_packages",
        "DELETE FROM export_artifacts",
    ):
        with app.connect() as c:
            c.execute(inside, {"id": at.split("/")[-1]})
            with pytest.raises(DBAPIError, match=r"final|permission denied"):
                c.execute(text(change))
    app.dispose()
    # A repeated job changes nothing.
    with owner.connect() as c:
        row = c.execute(
            text("SELECT id, project_id, input FROM jobs WHERE input ->> 'export' = :id"),
            {"id": made["id"]},
        ).one()
    service._make(Job(id=row.id, project_id=row.project_id, input=row.input, attempts=1))  # pyright: ignore[reportPrivateUsage]
    assert len(seen) == 1


@database
def test_three_at_a_time(researcher: Researcher, post: Post, seen: Seen) -> None:
    client = researcher("export-queue@example.com")
    _, document, section = written(client)
    for n in range(service.MOST_WAITING):
        change(client, section, f"Version {n}")
        ask(client, document)
    change(client, section, "One more")
    refused = client.post(f"{document}/exports")
    assert (refused.status_code, refused.json()["type"]) == (429, "exports_waiting")
    post.deliver()
    ask(client, document)


@database
def test_any_fault_is_told(
    researcher: Researcher, post: Post, seen: Seen, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = researcher("export-fault@example.com")
    at, document, _ = written(client)
    made = ask(client, document)

    def breaks(*_: object) -> Export:
        raise RecursionError

    monkeypatch.setattr(service, "export", breaks)
    job = Job(project_id=at.split("/")[-1], input={"export": made["id"]}, attempts=3)
    job.max_attempts = 3
    with pytest.raises(RecursionError):
        service._make(job)  # pyright: ignore[reportPrivateUsage]
    assert client.get(f"{document}/exports").json()["items"][0]["status"] == "failed"


def test_a_document_that_would_hold_up_everyone_is_refused() -> None:
    table = Table(columns=1, rows=[[Cell(text="a")]], caption="T")
    lists = Contents(of="tables")

    def content(*blocks: Block) -> DocumentContent:
        return DocumentContent(sections=[Section(part="body", blocks=list(blocks))])

    assert service.too_large(content(lists, *[table] * 5000)) is None
    # The attack that the security review found: every list repeats every caption.
    assert "contents lists" in (service.too_large(content(*[lists] * 100, *[table] * 51)) or "")
    long = Paragraph(runs=[Run(text="x" * 1_000_000)])
    assert service.too_large(content(*[long] * 4)) is None
    assert "too long" in (service.too_large(content(*[long] * 5)) or "")
    # Small to send, large to write: a list repeats long captions, and so on.
    wordy = Table(columns=1, rows=[[Cell(text="a")]], caption="x" * 100_000)
    assert service.too_large(content(lists, *[wordy] * 10)) is None
    assert "too long" in (service.too_large(content(*[lists] * 50, wordy)) or "")
    broken = Paragraph(runs=[Run(text="\n" * 300_000)])
    assert "too long" in (service.too_large(content(broken)) or "")
    cells = Table(columns=1, rows=[[Cell(text="\t" * 300_000)]])
    assert "too long" in (service.too_large(content(cells)) or "")
    photo = Figure(image=b"x" * 1024 * 1024, width_cm=5)
    assert service.too_large(content(*[photo] * 80)) is None
    assert "pictures" in (service.too_large(content(*[photo] * 81)) or "")
    empty = Paragraph(runs=[])
    assert "too long" in (service.too_large(content(*[empty] * 20_001)) or "")


def test_a_new_page_layout_starts_only_where_it_changes() -> None:
    picture = uuid4()
    wide = Paragraph(runs=[Run(text="wide")], sideways=True)
    content = service.assemble(
        [
            ("", 1, "front", [Paragraph(runs=[Run(text="Title")])]),
            ("CONTENTS", 1, "front", [Contents(of="headings")]),
            ("ONE", 1, "body", [Paragraph(runs=[Run(text="a")])]),
            ("Wide", 2, "body", [wide, SavedFigure(picture=picture, width_cm=5)]),
        ],
        {picture: b"image"},
    )
    assert [(s.part, s.sideways, len(s.blocks)) for s in content.sections] == [
        ("front", False, 3),
        ("body", False, 2),
        ("body", True, 2),
        ("body", False, 1),
    ]
    last = content.sections[-1].blocks[0]
    assert isinstance(last, Figure)
    assert last.image == b"image"


@pytest.mark.sandbox
@pytest.mark.usefixtures("bucket")
def test_a_written_document_is_really_exported(researcher: Researcher, post: Post) -> None:
    client = researcher("export-real@example.com")
    at, document, section = written(client)
    change(client, section, "Women walk far to fetch water in the dry season. " * 60)
    began = time.monotonic()
    made = ask(client, document)
    post.deliver()
    assert time.monotonic() - began < 90
    mine = f"{at}/exports/{made['id']}"
    shown = client.get(mine).json()
    assert shown["status"] == "ready", shown
    assert [c["rule"] for c in shown["checks"] if not c["ok"]] == []
    pdf = PdfReader(BytesIO(httpx.get(client.get(f"{mine}/pdf").json()["url"]).content))
    assert len(pdf.pages) == shown["pages"]
    assert re.search(r"Women\s+walk", pdf.pages[0].extract_text())
    word = Document(BytesIO(httpx.get(client.get(f"{mine}/docx").json()["url"]).content))
    assert word.paragraphs[0].text == "CHAPTER ONE"
