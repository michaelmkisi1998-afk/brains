"""Pages found by looking up the words in the file as LibreOffice laid it out."""

import zipfile
from pathlib import Path

import pytest

from modules.documents.schemas import Block, DocumentContent, Heading, Paragraph, Run, Section
from sandbox import word_pages
from sandbox.word_pages import check_pages, pages_of


def p(text: str, marker: str | None = None) -> Paragraph:
    return Paragraph(runs=[Run(text=text)], marker=marker)


LAID_OUT = [
    "CONTENTS\nCHAPTER ONE ........ 2\n1.1 Background to the ..... 2",
    "CHAPTER ONE\nThis part considers\nwater.\n 1.  First",
    "1.1 Background to\nthe Study\nThe end",
]
BLOCKS: list[Block] = [
    Heading(level=1, text="Contents"),
    Heading(level=1, text="CHAPTER ONE"),
    p("This part considers water."),
    p("First", "1."),
    p("Not in the PDF"),
    Heading(level=2, text="1.1 Background to the Study"),
    p("Also not there"),
    p("The end"),
]


def test_words_are_found_in_order_and_not_in_the_contents_list() -> None:
    # Between pages 2 and 3 nobody can tell. Between two parts on page 3 it must be 3.
    assert pages_of(BLOCKS, LAID_OUT) == [1, 2, 2, 2, None, 3, 3, 3]


def test_no_page_is_given_when_most_headings_are_missing() -> None:
    assert pages_of(BLOCKS, ["Contents\nThe end"]) == [None] * len(BLOCKS)


@pytest.mark.parametrize(
    ("said", "marked", "laid_out", "pages", "count"),
    [
        (2, 2, None, [1, 2], 2),  # Word's marks add up, so LibreOffice is not asked.
        (3, 2, ["A", "", "B"], [1, 3], 3),  # They do not, but LibreOffice agrees with Word.
        (3, 2, ["A", "B"], [1, 2], 3),  # Nobody is certain, so only what both say is kept.
        (4, 2, ["", "A", "B"], [None, None], 4),
        (3, 2, None, [None, None], 3),
        (None, None, ["A", "", "B"], [1, 3], 3),  # Google Docs leaves no marks.
        (None, None, None, [None, None], None),
    ],
)
def test_who_is_believed_about_pages(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    said: int | None,
    marked: int | None,
    laid_out: list[str] | None,
    pages: list[int | None],
    count: int | None,
) -> None:
    source = tmp_path / "in.docx"
    with zipfile.ZipFile(source, "w") as package:
        if said:
            app = f"<Application>Microsoft Office Word</Application><Pages>{said}</Pages>"
            package.writestr("docProps/app.xml", app)
    first, second = Heading(level=1, text="A"), Heading(level=1, text="B")
    if marked:
        first.page, second.page = 1, 2
    content = DocumentContent(sections=[Section(part="body", blocks=[first, second])], pages=marked)

    def lay_out(_: Path) -> list[str] | None:
        return laid_out

    monkeypatch.setattr(word_pages, "lay_out", lay_out)
    check_pages(content, source)
    assert ([first.page, second.page], content.pages) == (pages, count)
