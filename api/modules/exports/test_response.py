from io import BytesIO
from typing import Any
from uuid import UUID, uuid4

import httpx2 as httpx
import pytest
from docx import Document
from docx.enum.text import WD_COLOR_INDEX
from pypdf import PdfReader

from conftest import Post, Researcher
from modules.documents.schemas import (
    Block,
    DocumentContent,
    Heading,
    Paragraph,
    Run,
    Section,
    Table,
)
from modules.exports.builder import Extra, build_docx
from modules.exports.response import HEADER, places, table
from modules.exports.test_builder import rules as rules
from modules.exports.test_exports import change, written
from modules.feedback.schemas import Changed, CommentWithChanges
from modules.rule_pack.schemas import FormatRules

ONE, TWO = uuid4(), uuid4()


def comment(
    number: int, *changes: tuple[UUID, list[str], list[str]], **other: Any
) -> CommentWithChanges:
    base: dict[str, Any] = {
        "id": uuid4(),
        "number": number,
        "comment": f"Comment {number}",
        "section_id": None,
        "section_name": None,
        "received_on": None,
        "reply": None,
        "status": "open",
        "resolved_at": None,
        "row_version": 1,
        "like_number": None,
    }
    made = [
        Changed(section_id=s, document_id=uuid4(), section_name="Aims", before=a, after=b)
        for s, a, b in changes
    ]
    return CommentWithChanges.model_validate(base | {"changes": made} | other)


def test_each_comment_finds_the_paragraphs_that_were_changed_for_it() -> None:
    saved = [(ONE, "", ["Title", "New title"]), (TWO, "Aims", ["Old", "New aim", "New aim two"])]
    some = [
        comment(1, (ONE, ["x"], ["New title"]), (TWO, [], ["New aim two"])),
        comment(2, (TWO, ["Gone"], [])),
        comment(3),
        comment(4, (uuid4(), [], ["In a section that is not here"])),
    ]
    changed, of = places(some, saved)
    # Counted through the document: Title 0, New title 1, Aims 2, Old 3, New aim 4, New aim two 5.
    assert sorted(changed) == [1, 2, 5]
    assert of == {1: {"changed1", "changed5"}, 2: {"changed2"}, 3: set(), 4: set()}


def test_the_table_hides_no_open_comment() -> None:
    some = [
        comment(1, (ONE, ["Old"], ["New"]), reply="Done", status="resolved"),
        comment(2),
        comment(3, (ONE, ["Old"], []), reply="I disagree: see page 4."),
    ]
    content, extra = table("Water", 3, some, {1: "ii, 4"})
    *words, made = content.sections[0].blocks
    assert isinstance(made, Table)
    assert extra.widths.keys() == {3}
    assert [[c.text for c in row] for row in made.rows] == [
        list(HEADER),
        ["1", "Comment 1", "Done", "In Aims. Before: Old Now: New", "ii, 4"],
        ["2", "Comment 2", "OPEN. No reply yet", "No change in the text", "-"],
        [
            "3",
            "Comment 3",
            "OPEN. I disagree: see page 4.",
            "In Aims. Before: Old This was taken out.",
            "-",
        ],
    ]
    assert "Comments still open: 2, 3." in str(words)


def test_only_changed_blocks_get_a_colour(rules: FormatRules) -> None:
    blocks: list[Block] = [
        Heading(level=1, text="ONE"),
        *(Paragraph(runs=[Run(text=t)]) for t in ("a", "b")),
    ]
    content = DocumentContent(sections=[Section(part="body", blocks=blocks)])
    built = build_docx(content, rules, extra=Extra(changed={2: "changed2"}))
    word = Document(BytesIO(built.docx))
    coloured = [
        p.text
        for p in word.paragraphs
        if any(r.font.highlight_color == WD_COLOR_INDEX.YELLOW for r in p.runs)
    ]
    assert coloured == ["b"]
    assert built.changed == ["changed2"]


@pytest.mark.sandbox
@pytest.mark.database
@pytest.mark.usefixtures("bucket")
def test_the_pages_are_those_of_the_finished_document(researcher: Researcher, post: Post) -> None:
    client = researcher("response-real@example.com")
    at, document, section = written(client)
    refused = client.post(f"{document}/responses")
    assert refused.json()["type"] == "no_comments"
    new = {"heading": "CHAPTER TWO", "level": 1, "after": section.split("/")[-1]}
    second = client.post(f"{document}/sections", json=new).json()["id"]
    change(client, section, "Women walk far to fetch water in the dry season. " * 120)
    items = [{"comment": "Say more.", "section_id": second}, {"comment": "Check the spelling."}]
    client.post(f"{at}/orders", json={"items": items})
    change(client, f"{document}/sections/{second}", "Wells are far apart.")
    made = client.post(f"{document}/responses").json()
    assert (made["comments"], made["open"]) == (2, 2)
    post.deliver()
    mine = f"{at}/responses/{made['id']}"
    assert client.get(mine).json()["status"] == "ready", client.get(mine).json()

    def get(name: str) -> bytes:
        return httpx.get(client.get(f"{mine}/{name}").json()["url"]).content

    copy = PdfReader(BytesIO(get("changes/pdf")))
    [page] = [n for n, p in enumerate(copy.pages, 1) if "apart" in p.extract_text()]
    assert page > 1
    [grid] = Document(BytesIO(get("table/docx"))).tables
    rows = [[c.text for c in row.cells] for row in grid.rows]
    assert [row[4] for row in rows] == ["Page", str(page), "-"]
    assert rows[1][3] == "In CHAPTER TWO. Now: Wells are far apart."
    assert "Say more." in PdfReader(BytesIO(get("table/pdf"))).pages[0].extract_text()
