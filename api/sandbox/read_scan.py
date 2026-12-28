"""Reads the words in a picture of a page, with how sure the program is of each."""

import csv
import io
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from itertools import pairwise

from PIL import Image

from sandbox.page_lines import Word

SURE = 70
"""Out of 100. A word below this is marked, and the researcher checks it."""
READABLE = 45
"""Below this, on average, the page is noise and not words."""
AT_ONCE = 2
SECONDS_A_PAGE = 100
COMMAND = ("tesseract", "-", "-", "-l", "eng+swa", "--psm", "1", "--dpi", "300", "tsv")


def is_blank(image: Image.Image) -> bool:
    """A scan of an empty page is never pure white, but it has almost nothing dark on it."""
    counts = image.convert("L").reduce(4).histogram()
    return sum(counts[:128]) < 0.001 * sum(counts)


def _recognise(image: Image.Image) -> str | None:
    data = io.BytesIO()
    image.save(data, "PNG", compress_level=1)
    try:
        done = subprocess.run(  # noqa: S603
            COMMAND,
            input=data.getvalue(),
            capture_output=True,
            check=True,
            timeout=SECONDS_A_PAGE,
            env={"OMP_THREAD_LIMIT": "1", "PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8"},
        )
    except subprocess.TimeoutExpired:
        return None
    except subprocess.CalledProcessError as error:
        if b"loading language" in error.stderr or b"load any languages" in error.stderr:
            raise  # The image is wrong, not the page.
        return None
    return done.stdout.decode("utf-8", "replace")


@dataclass
class Scan:
    words: list[Word]
    on_its_side: bool


def words_in(table: str, scale: float) -> Scan | None:
    """`scale` is dots for each point. None if the page could not be read."""
    lines: dict[tuple[str, ...], list[tuple[Word, float]]] = {}
    wide = high = 0.0
    for row in csv.DictReader(io.StringIO(table), delimiter="\t", quoting=csv.QUOTE_NONE):
        if row["level"] == "1":
            wide, high = int(row["width"]) / scale, int(row["height"]) / scale
        text, sure = (row["text"] or "").strip(), float(row["conf"])
        if row["level"] != "5" or not text or sure < 0:
            continue
        x, y = int(row["left"]) / scale, int(row["top"]) / scale
        right, bottom = x + int(row["width"]) / scale, y + int(row["height"]) / scale
        word = Word(text, x, y, right, bottom, unsure=sure < SURE)
        key = (row["block_num"], row["par_num"], row["line_num"])
        lines.setdefault(key, []).append((word, sure))
    found = [pair for line in lines.values() for pair in line]
    letters = sum(len(w.text) for w, _ in found)
    if not letters or sum(sure * len(w.text) for w, sure in found) / letters < READABLE:
        return None
    on_its_side = _turn_upright([[w for w, _ in line] for line in lines.values()], wide, high)
    for line in lines.values():
        # A page is never quite straight, so the words in one line are put level.
        tops = sorted(w.top for w, _ in line)
        bottoms = sorted(w.bottom for w, _ in line)
        for w, _ in line:
            w.top, w.bottom = tops[len(tops) // 2], bottoms[len(bottoms) // 2]
    return Scan([w for w, _ in found], on_its_side)


def _turn_upright(lines: list[list[Word]], wide: float, high: float) -> bool:
    """Tesseract reads a turned page, but gives each word's place on the page as it was scanned.

    The way that the words of a line follow each other shows how the page was turned.
    """
    pairs = [pair for line in lines for pair in pairwise(line)]
    across = sum(b.x0 - a.x0 for a, b in pairs)
    down = sum(b.top - a.top for a, b in pairs)
    on_its_side = abs(down) > abs(across)
    if not on_its_side and across >= 0:
        return False
    for w in (w for line in lines for w in line):
        x0, x1, top, bottom = w.x0, w.x1, w.top, w.bottom
        if not on_its_side:
            w.x0, w.x1, w.top, w.bottom = wide - x1, wide - x0, high - bottom, high - top
        elif down > 0:
            w.x0, w.x1, w.top, w.bottom = top, bottom, wide - x1, wide - x0
        else:
            w.x0, w.x1, w.top, w.bottom = high - bottom, high - top, x0, x1
    return on_its_side


def read_scans(images: list[tuple[Image.Image, float]]) -> list[Scan | None]:
    with ThreadPoolExecutor(AT_ONCE) as pool:
        tables = list(pool.map(_recognise, [image for image, _ in images]))
    return [
        None if table is None else words_in(table, scale)
        for table, (_, scale) in zip(tables, images, strict=True)
    ]
