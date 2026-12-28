"""Measures a finished PDF, so that the page rules are checked on what is really on the page.

    python3 -I measure_pdf.py

The PDF comes in on stdin and JSON goes out. Sizes are in points, and heights count from the
bottom of the page, as they do in a PDF. Runs only inside the sandbox image.
"""

import json
import subprocess
import sys
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterator
from functools import cache
from io import BytesIO
from typing import Any

if __name__ == "__main__":
    sys.path[:0] = ["/opt/packages"]

from pdfminer.converter import PDFLayoutAnalyzer
from pdfminer.layout import LTChar, LTFigure, LTImage, LTPage
from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
from pdfminer.pdfpage import PDFPage


class _Pages(PDFLayoutAnalyzer):
    """Keeps the letters where they stand. Guessing at paragraphs would only cost time."""

    page: LTPage

    def receive_layout(self, ltpage: LTPage) -> None:
        self.page = ltpage


def _inside(thing: Any) -> Iterator[Any]:
    for one in thing:
        if isinstance(one, LTFigure):
            yield from _inside(one)
        else:
            yield one


@cache
def _has(font: str) -> list[tuple[int, int]]:
    """The letters in a font. A PDF names the font even where it could only draw an empty box."""
    asked = ["fc-list", f":postscriptname={font}", "--format", "%{charset}\\n"]
    done = subprocess.run(asked, capture_output=True, check=True, text=True)  # noqa: S603
    ends = (part.split("-") for part in done.stdout.split())
    return [(int(e[0], 16), int(e[-1], 16)) for e in ends]


@cache
def _is_missing(font: str, letter: str) -> bool:
    if unicodedata.category(letter)[0] in "CZ":  # Nothing to draw.
        return False
    return not any(a <= ord(letter) <= b for a, b in _has(font))


def _lines(letters: list[LTChar]) -> list[dict[str, Any]]:
    rows: dict[float, list[LTChar]] = defaultdict(list)
    for letter in letters:
        if letter.get_text().strip():
            rows[round(letter.matrix[5], 1)].append(letter)
    lines: list[dict[str, Any]] = []
    for height, row in sorted(rows.items(), reverse=True):
        row.sort(key=lambda c: c.x0)
        sizes = Counter(round(c.size, 1) for c in row)
        lines.append(
            {
                "left": round(row[0].x0, 2),
                "right": round(max(c.x1 for c in row), 2),
                "height": height,
                "size": sizes.most_common(1)[0][0],
                "sizes": sorted(sizes),
                "fonts": sorted({c.fontname.split("+")[-1] for c in row}),
                "text": "".join(c.get_text() for c in row),
                "missing": sorted(
                    {
                        letter
                        for c in row
                        for letter in c.get_text()
                        if _is_missing(c.fontname.split("+")[-1], letter)
                    }
                ),
            }
        )
    return lines


def measure(data: bytes) -> dict[str, Any]:
    tools = PDFResourceManager()
    device = _Pages(tools, laparams=None)
    reader = PDFPageInterpreter(tools, device)
    pages: list[dict[str, Any]] = []
    for page in PDFPage.get_pages(BytesIO(data)):
        reader.process_page(page)
        inside = list(_inside(device.page))
        pages.append(
            {
                "width": round(device.page.width, 2),
                "height": round(device.page.height, 2),
                "lines": _lines([c for c in inside if isinstance(c, LTChar)]),
                "pictures": [
                    [round(n, 2) for n in i.bbox] for i in inside if isinstance(i, LTImage)
                ],
            }
        )
    return {"pages": pages}


if __name__ == "__main__":
    print(json.dumps(measure(sys.stdin.buffer.read())))
