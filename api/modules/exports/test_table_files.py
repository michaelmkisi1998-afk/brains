"""The writers alone. Excel files are read back with openpyxl, which others wrote."""

import csv
from io import BytesIO, StringIO
from time import perf_counter
from typing import Any
from unicodedata import normalize
from zipfile import ZipFile

import openpyxl  # pyright: ignore[reportMissingModuleSource, reportMissingTypeStubs]
import pytest

from modules.exports import table_files
from modules.exports.record_tables import Table
from modules.exports.table_files import (
    BOOKS,
    CUT,
    EQUALS_AT,
    MOST_LETTERS,
    PLUS_MINUS,
    Cell,
    CsvBook,
    ExcelBook,
    column_letters,
    csv_text,
)

Tables = dict[str, tuple[list[str], list[list[Cell]]]]


def made(format: str, tables: Tables) -> bytes:
    file = BytesIO()
    with BOOKS[format](file) as book:
        places = [book.add_table(name, header) for name, (header, _) in tables.items()]
        for at, (_, rows) in zip(places, tables.values(), strict=True):
            for row in rows:
                book.add(at, row)
        book.close()
    return file.getvalue()


def from_csv(data: bytes, name: str) -> list[list[str]]:
    with ZipFile(BytesIO(data)) as z:
        text = z.read(f"{name}.csv").decode("utf-8-sig")
    return list(csv.reader(StringIO(text, newline=""), strict=True))


def from_excel(data: bytes) -> dict[str, Any]:
    return {sheet.title: sheet for sheet in openpyxl.load_workbook(BytesIO(data)).worksheets}


HARMFUL = [
    "=1+1",
    "+1+1",
    "-1+1",
    "@SUM(A1)",
    "\t1",
    " =1+1",
    "\u00a0=1+1",
    "\u200b=1+1",
    "\ufeff=1+1",
    "\uff1d1+1",
    "\uff0b1+1",
    "\uff0d1+1",
    "\uff20SUM(A1)",
    '=HYPERLINK("http://example.com","x")',
    "=cmd|'/C calc'!A0",
    "-2+3+cmd|'/C calc'!A0",
]
HARMLESS = [
    "Bahi",
    "0712000111",
    "007",
    "-5",
    "-5.25",
    "+255712000111",
    "12345678901234567890",
    "1e5",
    "a=b",
    "me@example.com",
    "Kisima - karibu",
    'She said "yes", then no',
    "two\nlines",
    "maize\n- beans",
    "2026-12-30",
    "  spaces  ",
    "Ng'ombe \U0001f404",
]


@pytest.mark.parametrize("text", HARMFUL)
def test_no_text_can_run_as_a_formula(text: str) -> None:
    assert csv_text(text) == f"'{text}"
    [header, [_, cell]] = from_csv(made("csv", {"t": ([text, text], [["x", text]])}), "t")
    assert header == [f"'{text}"] * 2
    assert cell == f"'{text}"
    sheet = from_excel(made("xlsx", {"t": ([text, text], [["x", text]])}))["t"]
    for where in ("A1", "B1", "B2"):
        assert sheet[where].data_type in ("s", "inlineStr"), "A text, never a formula"
        assert sheet[where].number_format == "@", "Also after someone edits it"


@pytest.mark.parametrize("text", HARMLESS)
def test_every_other_text_stays_as_it_was(text: str) -> None:
    assert from_csv(made("csv", {"t": (["a", "b"], [["x", text]])}), "t")[1][1] == text
    cell = from_excel(made("xlsx", {"t": (["a", "b"], [["x", text]])}))["t"]["B2"]
    assert (cell.value, cell.number_format) == (text, "@")


@pytest.mark.parametrize(
    ("text", "kept"),
    [
        ("a;=1+1", "a;'=1+1"),
        ('a;"=1+1', "a;\"'=1+1"),
        ("a\t@SUM(1)", "a\t'@SUM(1)"),
        ("a\n=1+1", "a\n'=1+1"),
        ("a;-cmd|' /C calc'!A0", "a;'-cmd|' /C calc'!A0"),
        ("a;+SUM(1)", "a;'+SUM(1)"),
        ("a; - b", "a; - b"),
        # Marked twice: for the whole cell, and in case that the tab or the line starts another.
        ("\t=1+1", "'\t'=1+1"),
        ("\r=1+1", "'\r'=1+1"),
        ("\n=1+1", "'\n'=1+1"),
        ("- maize\n- beans", "'- maize\n- beans"),
    ],
)
def test_a_semicolon_starts_a_new_cell_in_some_languages(text: str, kept: str) -> None:
    assert csv_text(text) == kept


def test_every_letter_that_looks_like_a_sign_is_known() -> None:
    signs = {chr(n) for n in range(0x110000) if normalize("NFKC", chr(n))[:1] in tuple("=+-@")}
    assert signs <= set(EQUALS_AT + PLUS_MINUS)


def test_numbers_stay_numbers() -> None:
    row: list[Cell] = [-5, -2.5, 0, 1e-7, 9_007_199_254_740_991, None, 999_999_999_999_999]
    header = [f"c{n}" for n in range(len(row))]
    [_, cells] = from_csv(made("csv", {"t": (header, [row])}), "t")
    assert cells == ["-5", "-2.5", "0", "1e-07", "9007199254740991", "", "999999999999999"]
    sheet = from_excel(made("xlsx", {"t": (header, [row])}))["t"]
    assert [c.data_type for c in sheet[2]] == ["n", "n", "n", "n", "s", "n", "n"]
    values = [c.value for c in sheet[2]]
    # Excel would show 9007199254740991 as ...990, so that one is a text.
    assert values == [-5, -2.5, 0, 1e-7, "9007199254740991", None, 999_999_999_999_999]


def test_the_csv_is_as_rfc_4180_says() -> None:
    rows: list[list[Cell]] = [["a,b", 'say "x"', "l1\r\nl2"], [None, 1, "Mchele"]]
    with ZipFile(BytesIO(made("csv", {"t": (["x", "y", "z"], rows)}))) as z:
        data = z.read("t.csv")
    # A byte order mark, quotes doubled, and a line end after every row.
    assert data == b'\xef\xbb\xbfx,y,z\r\n"a,b","say ""x""","l1\r\nl2"\r\n,1,Mchele\r\n'


def test_letters_that_xml_cannot_hold() -> None:
    text = "bell\x07 & <b> _x0041_ \uffff end\r\n"
    data = made("xlsx", {"t": (["a"], [[text]])})
    with ZipFile(BytesIO(data)) as z:
        inside = z.read("xl/worksheets/sheet1.xml").decode()
    # Excel's own way: _xHHHH_ is a letter, and a text that looks so gets its _ coded.
    coded = "bell_x0007_ &amp; &lt;b&gt; _x005F_x0041_ _xFFFF_ end_x000D_\n"
    assert f'<t xml:space="preserve">{coded}</t>' in inside
    assert from_excel(data)["t"]["A2"].value.startswith("bell")


def test_a_cell_holds_no_more_than_excel_allows() -> None:
    fits, long = "a" * 32_767, "a" * 32_768
    cows = "\U0001f404" * 16_384  # Two each for Excel, so 32,768.
    file = BytesIO()
    with ExcelBook(file) as book:
        at = book.add_table("t", ["a", "b", "c"])
        book.add(at, [fits, long, cows])
        book.close()
        assert book.cut == 2
    row = [c.value for c in from_excel(file.getvalue())["t"][2]]
    assert row[0] == fits
    for value, letter in ((row[1], "a"), (row[2], "\U0001f404")):
        assert value.endswith(CUT)
        assert set(value.removesuffix(CUT)) == {letter}, "No half letters"
        assert MOST_LETTERS - 1 <= len(value.encode("utf-16-le")) // 2 <= MOST_LETTERS
    assert from_csv(made("csv", {"t": (["a", "b"], [["x", long]])}), "t")[1][1] == long


def test_sheet_names_fit_and_differ() -> None:
    names = ["group-a_very_long_name_of_a_group_1", "group-a_very_long_name_of_a_group_2"]
    names += ["Rows", "rows", "a/b[c]"]
    sheets = from_excel(made("xlsx", {n: (["x"], [[n]]) for n in names}))
    assert list(sheets) == [
        "group-a_very_long_name_of_a_gro",
        "group-a_very_long_name_of_a (2)",
        "Rows",
        "rows (2)",
        "a_b_c_",
    ]
    assert [s["A2"].value for s in sheets.values()] == names


def test_a_long_table_goes_on_in_another_sheet(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(table_files, "MOST_ROWS", 3)
    rows: list[list[Cell]] = [[n] for n in range(5)]
    sheets = from_excel(made("xlsx", {"a": (["x"], rows), "b": (["y"], rows[:1])}))
    read = {name: [r[0].value for r in sheet.rows] for name, sheet in sheets.items()}
    assert read == {"a": ["x", 0, 1], "a (2)": ["x", 2, 3], "a (3)": ["x", 4], "b": ["y", 0]}
    [_, *lines] = from_csv(made("csv", {"a": (["x"], rows)}), "a")
    assert [r[0] for r in lines] == ["0", "1", "2", "3", "4"], "A CSV has no such limit"


def test_column_letters() -> None:
    assert [column_letters(n) for n in (1, 26, 27, 52, 702, 703, 16_384)] == [
        *("A", "Z", "AA", "AZ", "ZZ", "AAA", "XFD"),
    ]


def test_the_same_rows_make_the_same_file() -> None:
    tables: Tables = {"a": (["x"], [["1"], [2]]), "b": (["y"], [["z"]])}
    for format in BOOKS:
        assert made(format, tables) == made(format, tables)
    assert {"csv": CsvBook, "xlsx": ExcelBook} == BOOKS


@pytest.mark.parametrize("run", ["\n", "\t", ";", " ", '\n"', "\n-", ";-a", "\n\u200b"])
def test_a_long_run_in_one_answer_does_not_hold_up_the_worker(run: str) -> None:
    """As long as a record may be. Read again from each letter, this took many minutes."""
    long = run * (400_000 // len(run))
    began = perf_counter()
    csv_text(long + "=1+1")
    assert perf_counter() - began < 5


def test_many_columns_do_not_hold_up_the_api() -> None:
    """The names are made unique while someone waits. It took 27 seconds for 15,000."""
    table, began = Table("records", "", ["_id"]), perf_counter()
    for n in range(30_000):
        table.add("crops", f"c{n}")
    table.add("crops", "C7")
    assert perf_counter() - began < 5
    assert table.columns[-1] == "crops/C7~2"
