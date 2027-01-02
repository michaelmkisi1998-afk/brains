"""Tables written row by row into one file: an Excel workbook, or a zip with a CSV for each table.

Nothing is held in memory but the last rows. The first table goes straight into the file. The
others are filled at the same time, so they wait on the disk until the first one is finished.

No cell can run as a formula. A text that a program could take for one gets an apostrophe in CSV,
which has no other way to say "this is text". Excel files do have one, so there nothing is changed.
"""

import csv
import re
from collections.abc import Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from gzip import GzipFile
from io import StringIO
from shutil import copyfileobj
from tempfile import TemporaryFile
from types import TracebackType
from typing import IO, ClassVar, Self
from xml.sax.saxutils import escape, quoteattr
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

Cell = str | int | float | None

FLUSH = 256 * 1024
"""Letters that wait before they are written."""
LEVEL = 6
MOST_ROWS = 1_048_576
MOST_COLUMNS = 16_384
MOST_LETTERS = 32_767
"""All three are Excel's own limits, for a sheet and for a cell."""
MOST_SHEET_BYTES = 2_000_000_000
"""Above this, a zip needs a form that makes Excel say that the file is damaged."""
CUT = " [CUT HERE. Excel holds no more in one cell. The CSV export has all of it.]"

EQUALS_AT = "=\u207c\u208c\u2a75\u2a76\ufe66\uff1d@\ufe6b\uff20"
PLUS_MINUS = "+\u207a\u208a\ufb29\ufe62\uff0b\u2212\u207b\u208b\ufe63\uff0d-"
"""Every letter that could be read as = @ + or -, such as the wide ones of Asian keyboards."""
_HIDDEN = "\\s\x00-\x1f\x7f\u00ad\u180e\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff"
_STARTS = re.compile(f"[\t\r]|[{_HIDDEN}]*[{EQUALS_AT}{re.escape(PLUS_MINUS)}]")
_PLAIN_NUMBER = re.compile(r"[+-]?[0-9]+(\.[0-9]+)?")
_INSIDE = re.compile(
    f'([;\t\r\n](?:(?![\t\r\n])[{_HIDDEN}"])*+)(?=[{EQUALS_AT}]|[{re.escape(PLUS_MINUS)}][^;\t\r\n]*[(|!])'
)
"""Where Excel is set to another language, a semicolon starts a new cell, whatever the quotes say.
A list with dashes is left alone: without a bracket or a sheet name, it can do nothing.
A run ends at the next separator, or a text of only blank lines is read again from each one."""


def csv_text(text: str) -> str:
    """A plain number such as -5 or +255712000111 is harmless, and stays as it is."""
    if _STARTS.match(text) and not _PLAIN_NUMBER.fullmatch(text):
        text = f"'{text}"
    return _INSIDE.sub(r"\1'", text)


_ODD = re.compile("[&<>\x00-\x1f\x7f\ud800-\udfff\ufffe\uffff]|_x")
_UNSAFE = re.compile("[\x00-\x08\x0b-\x1f\x7f\ud800-\udfff\ufffe\uffff]")
_LOOKS_CODED = re.compile("_(?=x[0-9A-Fa-f]{4}_)")


def xml_text(text: str) -> str:
    """Letters that XML cannot hold are written as Excel does it: _x0007_."""
    if not _ODD.search(text):
        return text
    text = _LOOKS_CODED.sub("_x005F_", text)
    return escape(_UNSAFE.sub(lambda m: f"_x{ord(m[0]):04X}_", text))


def shortened(text: str) -> str | None:
    """None if it fits. Excel counts a letter such as an emoji as two."""
    if len(text) * 2 <= MOST_LETTERS:
        return None
    data = text.encode("utf-16-le", "surrogatepass")
    if len(data) // 2 <= MOST_LETTERS:
        return None
    return data[: (MOST_LETTERS - len(CUT)) * 2].decode("utf-16-le", "ignore") + CUT


def column_letters(number: int) -> str:
    """A for 1, Z for 26, AA for 27."""
    out = ""
    while number:
        number, rest = divmod(number - 1, 26)
        out = chr(65 + rest) + out
    return out


@dataclass
class _Table:
    name: str
    header: list[Cell]
    waits: bool
    """On the disk, until the first table is finished."""
    out: IO[bytes] | GzipFile | None = None
    letters: list[str] = field(default_factory=list[str])
    size: int = 0
    """Of what waits in `letters`."""
    written: int = 0
    rows: int = 0
    parts: list[str] = field(default_factory=list[str])
    kept: list[IO[bytes]] = field(default_factory=list[IO[bytes]])


class Book:
    """Add the first table, then the others, then rows to any of them, then close it."""

    wide: ClassVar[bool] = True
    """A part of any size is allowed."""

    def __init__(self, file: IO[bytes]) -> None:
        self.zip = ZipFile(file, "w", ZIP_DEFLATED, compresslevel=LEVEL)
        self.tables: list[_Table] = []
        self.closed = False
        self.cut = 0
        """Cells that were too long."""

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        for table in self.tables:
            if not self.closed:
                with suppress(Exception):  # Nobody will read what was half written.
                    if table.out:
                        table.out.close()
            for one in table.kept:
                one.close()
        if not self.closed:
            with suppress(Exception):
                self.zip.close()

    def add_table(self, name: str, header: Sequence[str]) -> int:
        self.tables.append(_Table(name, list(header), waits=bool(self.tables)))
        self._begin(self.tables[-1])
        return len(self.tables) - 1

    def add(self, table: int, row: Sequence[Cell]) -> None:
        one = self.tables[table]
        if self._full(one):
            self._end(one)
            self._begin(one)
        self._put(one, self._line(one, row))

    def close(self) -> None:
        for table in self.tables:
            self._end(table)
            for part, kept in zip(table.parts, table.kept, strict=False):
                kept.seek(0)
                with GzipFile(fileobj=kept) as packed, self._open(part) as out:
                    copyfileobj(packed, out, FLUSH)
        self._finish()
        self.zip.close()
        self.closed = True

    def _put(self, table: _Table, text: str) -> None:
        table.letters.append(text)
        table.size += len(text)
        table.rows += 1
        if table.size >= FLUSH:
            self._flush(table)

    def _flush(self, table: _Table) -> None:
        assert table.out  # noqa: S101
        data = "".join(table.letters).encode()
        table.out.write(data)
        table.letters.clear()
        table.size, table.written = 0, table.written + len(data)

    def _open(self, name: str) -> IO[bytes]:
        # A fixed date, so that the same rows always make the same file.
        info = ZipInfo(name)
        info.compress_type = ZIP_DEFLATED
        return self.zip.open(info, "w", force_zip64=self.wide)

    def _begin(self, table: _Table) -> None:
        part = self._part(table)
        table.parts.append(part)
        if table.waits:
            table.kept.append(TemporaryFile())  # noqa: SIM115
            table.out = GzipFile(fileobj=table.kept[-1], mode="wb", compresslevel=1)
        else:
            table.out = self._open(part)
        table.rows = table.written = 0
        self._head(table)
        self._put(table, self._line(table, table.header))

    def _end(self, table: _Table) -> None:
        assert table.out  # noqa: S101
        self._foot(table)
        self._flush(table)
        table.out.close()

    def _full(self, table: _Table) -> bool:
        return False

    def _part(self, table: _Table) -> str:
        raise NotImplementedError

    def _head(self, table: _Table) -> None:
        raise NotImplementedError

    def _line(self, table: _Table, row: Sequence[Cell]) -> str:
        raise NotImplementedError

    def _foot(self, table: _Table) -> None:
        """What stands after the last row."""

    def _finish(self) -> None:
        """What the file needs besides the tables."""


class CsvBook(Book):
    """UTF-8 with the mark that Excel needs to know it, and lines as RFC 4180 has them."""

    def __init__(self, file: IO[bytes]) -> None:
        super().__init__(file)
        self.line = StringIO(newline="")
        self.writer = csv.writer(self.line, lineterminator="\r\n")

    def _part(self, table: _Table) -> str:
        return f"{table.name}.csv"

    def _head(self, table: _Table) -> None:
        table.letters.append("\ufeff")

    def _line(self, table: _Table, row: Sequence[Cell]) -> str:
        self.writer.writerow([csv_text(v) if type(v) is str else v for v in row])
        text = self.line.getvalue()
        self.line.seek(0)
        self.line.truncate()
        return text


SHEET = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE = "http://schemas.openxmlformats.org/package/2006"
KIND = "application/vnd.openxmlformats-officedocument.spreadsheetml"
MOST_EXACT = 10**15
"""Excel keeps 15 digits of a number, and quietly turns the rest into zeros."""


class ExcelBook(Book):
    """Every text is a text cell, with the text format, so that it stays one when it is edited."""

    wide = False

    def __init__(self, file: IO[bytes]) -> None:
        super().__init__(file)
        self.letters: list[str] = []
        self.sheets: dict[str, tuple[int, str]] = {}
        """By part: the place of its table, and its name. In the order that they are written."""
        self.names: set[str] = set()

    def _part(self, table: _Table) -> str:
        part = f"xl/worksheets/sheet{len(self.sheets) + 1}.xml"
        self.sheets[part] = (self.tables.index(table), self._name(table.name))
        while len(self.letters) < len(table.header):
            self.letters.append(column_letters(len(self.letters) + 1))
        return part

    def _name(self, wanted: str) -> str:
        """Excel allows 31 letters, some of them never, and no two that differ only by case."""
        wanted = re.sub(r"[\[\]:*?/\\\x00-\x1f]", "_", wanted).strip("'") or "sheet"
        name, n = wanted[:31], 1
        while name.casefold() in self.names:
            n += 1
            name = f"{wanted[: 28 - len(str(n))]} ({n})"
        self.names.add(name.casefold())
        return name

    def _full(self, table: _Table) -> bool:
        return table.rows >= MOST_ROWS or table.written + table.size >= MOST_SHEET_BYTES

    def _head(self, table: _Table) -> None:
        table.letters.append(f'{SHEET}<worksheet xmlns="{MAIN}"><sheetData>')

    def _foot(self, table: _Table) -> None:
        table.letters.append("</sheetData></worksheet>")

    def _line(self, table: _Table, row: Sequence[Cell]) -> str:
        number = table.rows + 1
        out = [f'<row r="{number}">']
        for letter, value in zip(self.letters, row, strict=False):
            if value is None or value == "":
                continue
            if type(value) is not str:
                if type(value) is float or -MOST_EXACT < value < MOST_EXACT:  # pyright: ignore[reportOperatorIssue]
                    out.append(f'<c r="{letter}{number}"><v>{value!r}</v></c>')
                    continue
                value = str(value)
            if (short := shortened(value)) is not None:
                value, self.cut = short, self.cut + 1
            out.append(
                f'<c r="{letter}{number}" s="1" t="inlineStr"><is>'
                f'<t xml:space="preserve">{xml_text(value)}</t></is></c>'
            )
        out.append("</row>")
        return "".join(out)

    def _finish(self) -> None:
        # In the order of the tables, with the parts of a long one next to each other.
        parts = list(self.sheets)
        shown = sorted(parts, key=lambda part: self.sheets[part][0])
        types = "".join(
            f'<Override PartName="/{part}" ContentType="{KIND}.worksheet+xml"/>' for part in parts
        )
        sheets = "".join(
            f'<sheet name={quoteattr(self.sheets[part][1])} sheetId="{n}" '
            f'r:id="rId{parts.index(part) + 1}"/>'
            for n, part in enumerate(shown, 1)
        )
        links = "".join(
            f'<Relationship Id="rId{n}" Type="{OFFICE}/worksheet" '
            f'Target="{part.removeprefix("xl/")}"/>'
            for n, part in enumerate(parts, 1)
        )
        style = f'<Relationship Id="rId{len(parts) + 1}" Type="{OFFICE}/styles"'
        rest: dict[str, str] = {
            "[Content_Types].xml": f'<Types xmlns="{PACKAGE}/content-types">'
            '<Default Extension="rels" '
            'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            f'<Override PartName="/xl/workbook.xml" ContentType="{KIND}.sheet.main+xml"/>'
            f'<Override PartName="/xl/styles.xml" ContentType="{KIND}.styles+xml"/>'
            f"{types}</Types>",
            "_rels/.rels": f'<Relationships xmlns="{PACKAGE}/relationships">'
            f'<Relationship Id="rId1" Type="{OFFICE}/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>",
            "xl/workbook.xml": f'<workbook xmlns="{MAIN}" xmlns:r="{OFFICE}">'
            f"<sheets>{sheets}</sheets></workbook>",
            "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="{PACKAGE}/relationships">'
            f'{links}{style} Target="styles.xml"/></Relationships>',
            # Style 1 is "text": number format 49.
            "xl/styles.xml": f'<styleSheet xmlns="{MAIN}">'
            '<fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>'
            '<fills count="2"><fill><patternFill patternType="none"/></fill>'
            '<fill><patternFill patternType="gray125"/></fill></fills>'
            '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border>'
            '</borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" '
            'borderId="0"/></cellStyleXfs><cellXfs count="2">'
            '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
            '<xf numFmtId="49" fontId="0" fillId="0" borderId="0" xfId="0" '
            'applyNumberFormat="1"/></cellXfs><cellStyles count="1">'
            '<cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>',
        }
        for name, text in rest.items():
            with self._open(name) as out:
                out.write((SHEET + text).encode())


BOOKS: dict[str, type[Book]] = {"csv": CsvBook, "xlsx": ExcelBook}
