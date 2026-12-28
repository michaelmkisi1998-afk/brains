"""Which page each part of a Word file starts on.

Word writes a mark where it last began each page, but it leaves some out, for example after a long
contents list. When its marks do not add up, LibreOffice lays out the file and the words are looked
up there. A page that is still in doubt stays empty.
"""

import re
import subprocess
import sys
import zipfile
from pathlib import Path

from modules.documents.schemas import Block, DocumentContent, Heading, Paragraph, Table
from sandbox.draft import MOST_PAGES, CannotRead

SECONDS = 120
MOST_TO_MATCH = 20_000


def pages_said_by_word(source: Path) -> int | None:
    with zipfile.ZipFile(source) as package:
        if "docProps/app.xml" not in package.namelist():
            return None
        if package.getinfo("docProps/app.xml").file_size > 1_000_000:
            return None
        text = package.read("docProps/app.xml").decode("utf-8", "replace")
    found = re.search(r"<Pages>(\d{1,6})</Pages>", text)
    return int(found.group(1)) if found and "Microsoft" in text else None


def _no_memory_limit() -> None:
    """LibreOffice claims far more than it uses. The container has a limit of its own."""
    if sys.platform != "win32":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (resource.RLIM_INFINITY, resource.RLIM_INFINITY))


def lay_out(source: Path) -> list[str] | None:
    """The words on each page, line by line. None if LibreOffice cannot do it."""
    folder = source.parent
    convert = ("soffice", "--headless", "--infilter=MS Word 2007 XML", "--convert-to", "pdf")
    try:
        subprocess.run(  # noqa: S603
            (*convert, "--outdir", str(folder), str(source)),
            capture_output=True,
            check=True,
            timeout=SECONDS,
            preexec_fn=_no_memory_limit,
        )
        done = subprocess.run(  # noqa: S603
            ("pdftotext", "-layout", str(source.with_suffix(".pdf")), "-"),  # noqa: S607
            capture_output=True,
            check=True,
            timeout=SECONDS,
        )
    except (subprocess.SubprocessError, OSError):
        return None
    pages = done.stdout.decode("utf-8", "replace").split("\f")
    return pages[:-1] or None


def _plain(text: str) -> str:
    return re.sub(r"\s+", "", text).casefold()


def _key(block: Block) -> str:
    if isinstance(block, Heading):
        return _plain(block.text)
    if isinstance(block, Paragraph):
        return _plain((block.marker or "") + "".join(r.text for r in block.runs))
    if isinstance(block, Table) and block.rows:
        return _plain("".join(c.text for c in block.rows[0]))
    return ""


def _find(key: str, lines: list[tuple[int, str]], start: int, end: int) -> int | None:
    for n in range(start, end):
        at, length = n, 0
        while at < end and lines[at][1] and key.startswith(lines[at][1], length):
            length += len(lines[at][1])
            at += 1
            if length == len(key) or length >= 60:
                return n
    return None


def pages_of(blocks: list[Block], pages: list[str]) -> list[int | None]:
    lines = [
        (number, plain)
        for number, text in enumerate(pages, 1)
        for line in text.splitlines()
        if (plain := _plain(line))
    ]
    found: dict[int, int] = {}
    headings = [n for n, block in enumerate(blocks) if isinstance(block, Heading)]
    # Headings first, in order. They hold everything between them in place.
    at = 0
    for n in headings:
        if (line := _find(_key(blocks[n]), lines, at, len(lines))) is not None:
            found[n], at = line, line + 1
    if headings and len(found) < len(headings) / 2:
        return [None] * len(blocks)
    ends = [len(lines)] * len(blocks)
    for n in reversed(range(len(blocks) - 1)):
        ends[n] = found.get(n + 1, ends[n + 1])
    at = 0
    for n, block in enumerate(blocks):
        if n not in found and (key := _key(block)):
            line = _find(key, lines, at, ends[n])
            if line is not None:
                found[n] = line
        at = found.get(n, at - 1) + 1
    result = [lines[found[n]][0] if n in found else None for n in range(len(blocks))]
    # What stands between two parts on one page is on that page too.
    before: int | None = None
    waiting: list[int] = []
    for n, page in enumerate(result):
        if page is None:
            waiting.append(n)
            continue
        if page == before:
            for m in waiting:
                result[m] = page
        before, waiting = page, []
    return result


def check_pages(content: DocumentContent, source: Path) -> None:
    said = pages_said_by_word(source)
    if content.pages and said in (None, content.pages):
        return
    laid_out = lay_out(source)
    blocks = [block for section in content.sections for block in section.blocks]
    if laid_out and len(laid_out) > MOST_PAGES:
        raise CannotRead("too_many_pages")
    if laid_out and len(blocks) <= MOST_TO_MATCH:
        pages = pages_of(blocks, laid_out)
    else:
        pages = [None] * len(blocks)
    sure = content.pages is None or (laid_out is not None and len(laid_out) == said)
    for block, page in zip(blocks, pages, strict=True):
        # When neither count can be trusted, only a page that both agree on is kept.
        block.page = page if sure or page == block.page else None
    if content.pages is None:
        content.pages = len(laid_out) if laid_out else None
    else:
        content.pages = said
