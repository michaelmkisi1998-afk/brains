"""Files read in the real sandbox image, by the real tesseract and LibreOffice."""

import time
from collections.abc import Callable
from io import BytesIO
from pathlib import Path

import pytest
from docx import Document
from PIL import Image, ImageDraw, ImageFont

from core.sandbox import (
    SandboxError,
    _run,  # pyright: ignore[reportPrivateUsage]
    docx_to_pdf,
)
from modules.documents.importer import CannotRead, read
from modules.documents.reader import read_docx
from modules.documents.schemas import Block, DocumentContent, Heading, Paragraph, Table
from modules.documents.test_reader import PRACTICE, make, texts
from sandbox.pdf_for_tests import Page, pdf, scan

pytestmark = [pytest.mark.sandbox, pytest.mark.xdist_group("reader")]


def blocks(content: DocumentContent) -> list[Block]:
    return [b for s in content.sections for b in s.blocks]


@pytest.mark.parametrize(
    ("name", "pages", "last"),
    [
        ("1-short-proposal", 13, ("APPENDIX I: QUESTIONNAIRE", 13)),
        ("2-long-dissertation", 124, ("APPENDIX III: INTERVIEW GUIDE", 124)),
        ("3-many-tables", 16, ("REFERENCES", 16)),
    ],
)
def test_the_practice_files(name: str, pages: int, last: tuple[str, int]) -> None:
    """Word itself counts these pages (docs/PAGE-PROOF.md)."""
    path = PRACTICE / f"{name}.docx"
    began = time.monotonic()
    content = read(path.read_bytes(), "docx")
    assert time.monotonic() - began < 30
    assert content.pages == pages
    headings = [b for b in blocks(content) if isinstance(b, Heading)]
    assert (headings[-1].text, headings[-1].page) == last
    assert all(b.page for b in headings)
    # The same words as when it is read here, with the newer packages of this computer.
    assert texts(content) == texts(read_docx(path))


def test_the_pdf_of_a_practice_file_holds_the_same_words() -> None:
    word = (PRACTICE / "3-many-tables.docx").read_bytes()
    from_word, from_pdf = read(word, "docx"), read(docx_to_pdf(word), "pdf")
    assert from_pdf.pages == 16
    assert not from_pdf.used_ocr
    assert [b.kind for b in blocks(from_pdf)] == [b.kind for b in blocks(from_word)]
    assert [t.split() for t in texts(from_pdf)] == [t.split() for t in texts(from_word)]
    rows = [[b.rows for b in blocks(c) if isinstance(b, Table)] for c in (from_pdf, from_word)]
    assert rows[0] == rows[1]


def test_pages_of_a_file_that_word_never_laid_out() -> None:
    doc = Document()
    for n in range(1, 4):
        doc.add_heading(f"Chapter {n}", 1)
        doc.add_paragraph(f"Words of chapter {n}")
        doc.add_page_break()
    out = BytesIO()
    doc.save(out)
    content = read(out.getvalue(), "docx")
    assert [b.page for b in blocks(content)] == [1, 1, 2, 2, 3, 3]


ROWS = (
    "CHAPTER TWO: LITERATURE REVIEW",
    "The household collects water from the river each morning.",
    "Wanawake na watoto huchota maji kila siku asubuhi.",
    "Many villages have no safe source of drinking water.",
)


def words_of(content: DocumentContent) -> str:
    return " ".join(texts(content))


def test_a_scanned_page_is_read_and_a_mixed_file_keeps_both() -> None:
    typed = Page().text(72, 80, "1.1 Typed title", font="bold").text(72, 110, "Typed words stay.")
    content = read(pdf(typed, Page().picture(scan(*ROWS), 0, 0, 595, 842)), "pdf")
    assert content.used_ocr
    assert content.pages == 2
    found = blocks(content)
    first = [b for b in found if b.page == 1]
    assert [b.kind for b in first] == ["heading", "paragraph"]
    assert isinstance(first[1], Paragraph)
    assert not any(r.unsure for r in first[1].runs)
    second = [b for b in found if b.page == 2]
    assert second[0] == Heading(level=1, text=ROWS[0], unsure=True, page=2)
    for row in ROWS[1:]:
        assert row in words_of(content)


def test_faint_words_are_marked_and_a_sideways_scan_is_read() -> None:
    page = scan(*ROWS, *["The answers were written down by hand and checked twice."] * 8)
    turned = page.rotate(90, expand=True)
    noisy = Image.new("L", (2480, 3508), 255)
    font = ImageFont.load_default(26)
    ImageDraw.Draw(noisy).text((300, 400), " ".join(ROWS[1:3]), fill=0, font=font)
    small = noisy.reduce(5).transform(
        noisy.size, Image.Transform.EXTENT, (0, 0, 496, 702), Image.Resampling.BILINEAR
    )
    noisy.paste(small.crop((0, 380, 2480, 460)), (0, 380))
    ImageDraw.Draw(noisy).text((300, 800), ROWS[3], fill=0, font=ImageFont.load_default(50))
    content = read(
        pdf(Page(842, 595).picture(turned, 0, 0, 842, 595), Page().picture(noisy, 0, 0, 595, 842)),
        "pdf",
    )
    assert ROWS[2] in words_of(content)
    assert not any(s.sideways for s in content.sections), "The page lay on its side, not its words"
    runs = [r for b in blocks(content) if isinstance(b, Paragraph) and b.page == 2 for r in b.runs]
    assert any(r.unsure for r in runs)
    assert any(ROWS[3][:20] in r.text and not r.unsure for r in runs)


ROW = f"<w:tr>{'<w:tc><w:p/></w:tc>' * 50}</w:tr>"
WORD = "<w:p><w:r><w:t>x</w:t></w:r></w:p>"
HOSTILE: dict[str, tuple[Callable[[], bytes], str]] = {
    "deep": (lambda: make("<w:sdt><w:sdtContent>" * 5000), "broken"),
    "a million empty paragraphs": (lambda: make("<w:p/>" * 1_000_000), "empty"),
    "a million short paragraphs": (lambda: make(WORD * 1_000_000), "too_big"),
    "many large tables": (lambda: make(f"<w:tbl>{ROW}</w:tbl>" * 20_000), "too_big"),
}


@pytest.mark.parametrize(("data", "reason"), HOSTILE.values(), ids=HOSTILE.keys())
def test_a_hostile_file_ends_cleanly(data: Callable[[], bytes], reason: str) -> None:
    began = time.monotonic()
    with pytest.raises(CannotRead) as caught:
        read(data(), "docx")
    assert caught.value.reason == reason
    assert time.monotonic() - began < 90


def test_a_frozen_reader_is_stopped() -> None:
    # Many thousand curves make one page take minutes, and it gets 5 seconds here.
    page = Page()
    page.drawn = [f"0 0 m {n % 500} 9 9 9 {n % 700} {n % 800} c S" for n in range(400_000)]
    from core import sandbox

    raw = sandbox.read_file(pdf(page), "pdf", seconds=20)
    assert raw == b'{"cannot": "too_slow"}'


@pytest.mark.parametrize("script", ["exit 3", 'exec timeout "$1" sleep 60'])
def test_a_failed_sandbox_is_not_the_files_fault(
    script: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from core import sandbox

    monkeypatch.setattr(sandbox, "READ", script)
    with pytest.raises(SandboxError, match="failed with code"):
        sandbox.read_file(b"", "pdf", seconds=1)


def test_the_reader_has_no_network_and_cannot_change_itself() -> None:
    script = "ls /sys/class/net; touch /opt/brains/x 2>/dev/null && echo wrote; ls -a /opt/brains"
    assert _run(script, b"", 20).decode().split() == ["lo", ".", "..", "modules", "sandbox"]


def test_an_answer_that_is_too_long_is_cut_off(monkeypatch: pytest.MonkeyPatch) -> None:
    from core import sandbox

    monkeypatch.setattr(sandbox, "MOST_CONTENT", 100)
    with pytest.raises(SandboxError, match="too much"):
        read(Path(PRACTICE / "1-short-proposal.docx").read_bytes(), "docx")
