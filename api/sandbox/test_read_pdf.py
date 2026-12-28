"""The PDF reader without tesseract, which is only in the sandbox image."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from modules.documents.schemas import (
    Block,
    Contents,
    DocumentContent,
    Figure,
    Heading,
    Paragraph,
    Table,
)
from sandbox import read_pdf as module
from sandbox.draft import CannotRead
from sandbox.pdf_for_tests import Page, pdf
from sandbox.read_pdf import read_pdf
from sandbox.read_scan import Scan, words_in

# Each of these lines nearly fills the page from 72 to 523, so the next word would not fit.
FULL = "Households that travel further to a water point tend to collect less water each day"
FULL_2 = "and the time spent on it falls mainly on women and on older children in the village"

Read = Callable[..., DocumentContent]


@pytest.fixture
def read(tmp_path: Path) -> Read:
    def read(*pages: Page) -> DocumentContent:
        path = tmp_path / "in.pdf"
        path.write_bytes(pdf(*pages))
        return read_pdf(path)

    return read


def blocks(content: DocumentContent) -> list[Block]:
    return [b for s in content.sections for b in s.blocks]


def text_of(block: Block) -> str:
    if isinstance(block, Paragraph):
        return "".join(r.text for r in block.runs)
    return block.text if isinstance(block, Heading) else ""


def test_lines_become_paragraphs_and_titles_are_unsure(read: Read) -> None:
    page = Page().text(72, 80, "1.1 Background", font="bold")
    page.lines(72, 110, FULL, FULL_2, "in the dry season.", "A new thought starts here.")
    page.lines(72, 180, "1.  First item", "2.  Second item")
    found = blocks(read(page))
    assert found[0] == Heading(level=2, text="1.1 Background", unsure=True, page=1)
    assert [text_of(b) for b in found[1:]] == [
        f"{FULL} {FULL_2} in the dry season.",
        "A new thought starts here.",
        "First item",
        "Second item",
    ]
    assert [b.marker for b in found[3:] if isinstance(b, Paragraph)] == ["1.", "2."]


def test_a_paragraph_runs_over_the_page_and_keeps_its_first_page(read: Read) -> None:
    first = Page().lines(72, 700, FULL, FULL_2)
    second = Page().lines(72, 80, "because the nearest source is dry.", "Another paragraph.")
    content = read(first, second)
    assert [(b.page, text_of(b)) for b in blocks(content)] == [
        (1, f"{FULL} {FULL_2} because the nearest source is dry."),
        (2, "Another paragraph."),
    ]
    assert content.pages == 2


def test_a_cut_word_is_mended_only_when_that_is_certain(read: Read) -> None:
    page = Page().lines(
        72,
        80,
        "The household was asked about each source of the water and of the other house-",
        "hold needs, and the answers that people gave were nearly always about the self-",
        "reported use.",
    )
    (only,) = blocks(read(page))
    assert "the other household needs" in text_of(only)
    assert "the self-reported use." in text_of(only)


def test_running_titles_and_page_numbers_are_removed_and_counted(read: Read) -> None:
    pages = [
        Page()
        .text(200, 40, "Water use in Kijiji A")
        .text(72, 120 + 50 * n, f"Only on page {n}")
        .text(295, 810, str(n + 4))
        for n in range(1, 4)
    ]
    content = read(*pages)
    assert [text_of(b) for b in blocks(content)] == [f"Only on page {n}" for n in range(1, 4)]
    assert content.lost == {"header_or_footer": 2}


def test_a_lone_number_at_the_foot_is_kept(read: Read) -> None:
    content = read(Page().text(72, 100, "Words").text(295, 810, "2019"), Page().text(72, 100, "x"))
    assert "2019" in [text_of(b) for b in blocks(content)]
    assert content.lost == {}


def test_roman_page_numbers_mark_the_front_part(read: Read) -> None:
    pages = [Page().text(72, 200 + 30 * n, f"Page of {n}") for n in range(4)]
    for page, number in zip(pages, ("i", "ii", "1", "2"), strict=True):
        page.text(295, 810, number)
    assert [(s.part, len(s.blocks)) for s in read(*pages).sections] == [("front", 2), ("body", 2)]


def test_a_ruled_table_with_joined_cells_and_its_caption(read: Read) -> None:
    page = Page().text(72, 80, "Table 1: Water use by season")
    page.grid([72, 200, 300], [100, 120, 140])
    page.rule(72, 160, 400, 160).rule(72, 100, 72, 160).rule(400, 100, 400, 160)
    page.rule(300, 100, 400, 100).rule(300, 120, 400, 120).rule(300, 140, 400, 140)
    page.rule(200, 140, 200, 160).rule(300, 120, 300, 160)
    page.drawn = [x for x in page.drawn if not x.startswith("300 742 m 300")]
    page.rule(300, 120, 300, 140)
    page.text(80, 114, "Group").text(210, 114, "Season")
    page.text(80, 134, "Near").text(210, 134, "31").text(310, 134, "40")
    page.text(80, 154, "Far").text(210, 154, "12").text(310, 154, "18")
    (table,) = blocks(read(page))
    assert isinstance(table, Table)
    assert table.caption == "Water use by season"
    assert [[(c.text, c.across) for c in row] for row in table.rows] == [
        [("Group", 1), ("Season", 2)],
        [("Near", 1), ("31", 1), ("40", 1)],
        [("Far", 1), ("12", 1), ("18", 1)],
    ]


def test_a_table_that_runs_over_the_page_is_one_table(read: Read) -> None:
    def part(top: float, *names: str) -> Page:
        page = Page().grid([72, 200, 300], [top + 20 * n for n in range(len(names) + 1)])
        for n, name in enumerate(names):
            page.text(80, top + 14 + 20 * n, name).text(210, top + 14 + 20 * n, f"{name} 2")
        return page

    found = blocks(read(part(700, "Head", "a"), part(72, "Head", "b")))
    assert len(found) == 1
    assert isinstance(found[0], Table)
    assert [row[0].text for row in found[0].rows] == ["Head", "a", "b"]


def test_rows_with_no_lines_keep_their_words_apart(read: Read) -> None:
    page = Page()
    for n, row in enumerate((("Village", "People"), ("Mfano", "31"), ("Majaribio", "40"))):
        page.text(72, 100 + 14 * n, row[0]).text(300, 100 + 14 * n, row[1])
    content = read(page)
    assert [text_of(b) for b in blocks(content)] == [
        "Village\tPeople",
        "Mfano\t31",
        "Majaribio\t40",
    ]
    assert any("without lines" in w for w in content.warnings)


def test_two_columns_are_reported_and_one_is_not(read: Read) -> None:
    page = Page()
    for n in range(20):
        page.text(72, 80 + 14 * n, "The wells were tested every week in").text(
            310, 80 + 14 * n, "both seasons and the results were kept."
        )
    plain = Page()
    for n in range(20):
        words = "The wells were tested every week in both seasons and all the results were kept."
        plain.text(72, 80 + 14 * n, words[n % 7 :])
    assert [w for w in read(page, plain).warnings if "columns" in w] == [
        "Page 1 seems to have two columns side by side. Its words may be in the wrong order."
    ]


def test_a_picture_becomes_a_figure_with_its_caption(read: Read) -> None:
    page = (
        Page().text(72, 80, "Before").picture(Image.new("RGB", (90, 60), "red"), 72, 100, 144, 96)
    )
    page.text(72, 220, "Figure 1: A red box").text(72, 260, "After")
    found = blocks(read(page))
    assert [b.kind for b in found] == ["paragraph", "figure", "paragraph"]
    assert isinstance(found[1], Figure)
    assert found[1].caption == "A red box"
    assert round(found[1].width_cm, 2) == 5.08  # 144 points are 2 inches.


def test_a_contents_list_is_replaced(read: Read) -> None:
    dots = "." * 60
    page = Page().text(200, 80, "TABLE OF CONTENTS", font="bold")
    page.lines(72, 110, f"CHAPTER ONE: START{dots}1", f"1.1 Background{dots}1")
    content = read(
        page, Page().text(72, 80, "CHAPTER ONE: START", font="bold").text(72, 110, "Text")
    )
    found = blocks(content)
    assert [b.kind for b in found] == ["heading", "contents", "heading", "paragraph"]
    assert found[1] == Contents(of="headings", page=1)
    assert found[2].page == 2


def test_notes_and_drawings_are_counted(read: Read) -> None:
    page = Page().text(72, 80, "Words").note("Text").note("FreeText").note("Link")
    for n in range(8):
        page.rule(72 + 9 * n, 300, 100 + 11 * n, 420)
    assert read(page).lost == {"comment": 1, "text_box": 1, "drawing": 1}


def test_a_page_turned_sideways(read: Read) -> None:
    for angle in (90, 180, 270):
        turned = Page(842, 595, rotate=angle).text(72, 80, "Turned words").text(72, 110, "in order")
        content = read(Page(842, 595).text(72, 80, "Wide"), turned)
        assert [s.sideways for s in content.sections] == [True]
        assert [text_of(b) for b in blocks(content)] == ["Wide", "Turned words", "in order"]


# Scans, with the answer of tesseract given by hand


def table(*rows: tuple[int, int, str, float]) -> str:
    """Line, left, word and how sure. One line is 60 dots high and 100 below the last."""
    names = "level page_num block_num par_num line_num word_num left top width height conf text"
    out = "\t".join(names.split()) + "\n"
    for line, left, word, sure in rows:
        cells = (5, 1, 1, 1, line, 1, left, 300 + 100 * line, 30 * len(word), 60, sure, word)
        out += "\t".join(str(c) for c in cells) + "\n"
    return out


def as_scan(monkeypatch: pytest.MonkeyPatch, *answers: str) -> None:
    waiting = list(answers)

    def read_scans(images: list[tuple[Image.Image, float]]) -> list[Scan | None]:
        return [words_in(waiting.pop(0), scale) for _, scale in images]

    monkeypatch.setattr(module, "read_scans", read_scans)


def scanned(shade: int = 200) -> Page:
    page: Any = Image.new("L", (595, 842), 255)
    page.paste(shade, (60, 60, 500, 400))
    page.paste(0, (60, 60, 500, 120))
    return Page().picture(page, 0, 0, 595, 842)


@pytest.mark.parametrize("turn", [0, 90, 180, 270])
def test_a_turned_scan_is_put_upright(turn: int) -> None:
    """Two lines on a page of 1000 by 2000 dots, as they lie after each turn to the right."""
    upright = [(1, 100, 50, 80, 20, "Maji"), (1, 200, 50, 90, 20, "safi")]
    upright += [(2, 100, 90, 60, 20, "leo"), (2, 180, 90, 70, 20, "asubuhi")]
    names = "level page_num block_num par_num line_num word_num left top width height conf text"
    wide, high = (1000, 2000) if turn in (0, 180) else (2000, 1000)
    rows = [names.split(), [1, 1, 0, 0, 0, 0, 0, 0, wide, high, -1, ""]]
    for line, x, y, w, h, word in upright:
        place = {
            0: (x, y, w, h),
            90: (2000 - y - h, x, h, w),
            180: (1000 - x - w, 2000 - y - h, w, h),
            270: (y, 1000 - x - w, h, w),
        }[turn]
        rows.append([5, 1, 1, 1, line, 1, *place, 95, word])
    scan = words_in("\n".join("\t".join(map(str, r)) for r in rows), 1)
    assert scan
    assert scan.on_its_side == (turn in (90, 270))
    assert [(w.text, w.x0, w.top, w.x1, w.bottom) for w in scan.words] == [
        (word, x, y, x + w, y + h) for _, x, y, w, h, word in upright
    ]


def test_unsure_words_of_a_scan_are_marked(read: Read, monkeypatch: pytest.MonkeyPatch) -> None:
    words = [(1, 300, "Maji", 96.0), (1, 460, "safi", 69.9), (1, 620, "kijijini", 70.0)]
    more = [(1, 900 + 160 * n, "leo", 95.0) for n in range(4)]
    as_scan(monkeypatch, table(*words, *more))
    content = read(Page().text(72, 80, "A typed page."), scanned())
    typed, read_out = blocks(content)
    assert isinstance(typed, Paragraph)
    assert isinstance(read_out, Paragraph)
    assert [(r.text, r.unsure) for r in typed.runs] == [("A typed page.", False)]
    assert [(r.text, r.unsure) for r in read_out.runs] == [
        ("Maji ", False),
        ("safi ", True),
        ("kijijini leo leo leo leo", False),
    ]
    assert (read_out.page, content.used_ocr, content.lost) == (2, True, {})


def test_an_unreadable_page_is_counted_and_kept_as_a_picture(
    read: Read, monkeypatch: pytest.MonkeyPatch
) -> None:
    as_scan(monkeypatch, table(*((n, 300, "x#~", 20.0) for n in range(12))))
    content = read(Page().text(72, 80, "Typed"), scanned())
    assert content.lost == {"page": 1}
    assert [b.kind for b in blocks(content)] == ["paragraph", "figure"]
    assert not content.used_ocr


def test_an_empty_scanned_page_is_not_lost(read: Read, monkeypatch: pytest.MonkeyPatch) -> None:
    as_scan(monkeypatch, table())
    blank = Page().picture(Image.new("L", (595, 842), 250), 0, 0, 595, 842)
    content = read(Page().text(72, 80, "Typed"), blank)
    assert (content.lost, len(blocks(content)), content.pages) == ({}, 1, 2)


def test_the_unseen_words_behind_a_scan_are_not_trusted(
    read: Read, monkeypatch: pytest.MonkeyPatch
) -> None:
    as_scan(monkeypatch, table(*((1, 300 + 200 * n, "right", 95.0) for n in range(7))))
    page = scanned()
    for n in range(12):
        page.text(72, 100 + 20 * n, "wrong words that nobody can see on the page", mode=3)
    (only,) = blocks(read(page))
    assert text_of(only) == " ".join(["right"] * 7)


def test_a_typed_page_around_a_large_picture_is_not_a_scan(
    read: Read, monkeypatch: pytest.MonkeyPatch
) -> None:
    as_scan(monkeypatch, table((1, 300, "Map", 90.0)))
    page = Page().picture(Image.new("RGB", (90, 90), "blue"), 50, 100, 500, 600)
    page.text(72, 730, "Figure 1: Map of the study area")
    content = read(page)
    (only,) = blocks(content)
    assert isinstance(only, Figure)
    assert only.caption == "Map of the study area"
    assert (content.used_ocr, content.lost) == (False, {})


# Limits


def test_too_many_pages_and_rubbish_are_refused(tmp_path: Path) -> None:
    path = tmp_path / "in.pdf"
    path.write_bytes(pdf(*[Page() for _ in range(201)]))
    with pytest.raises(CannotRead, match="too_many_pages"):
        read_pdf(path)
    path.write_bytes(pdf(*[Page() for _ in range(3)]))
    with pytest.raises(CannotRead, match="empty"):
        read_pdf(path)
    path.write_bytes(b"%PDF-1.7\n" + b"x" * 500 + b"\n%%EOF")
    with pytest.raises(CannotRead, match="broken"):
        read_pdf(path)
