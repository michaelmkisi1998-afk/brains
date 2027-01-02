"""What the sandbox script accepts and refuses. The virus scan itself is in test_file_sandbox.py."""

import gzip
import io
import time
import zipfile
import zlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import check_file
import pytest
from check_file import Refused, check_word, definitions_are_fresh
from pypdf import PdfWriter
from pypdf.actions import JavaScript
from pypdf.generic import (
    ArrayObject,
    ByteStringObject,
    DictionaryObject,
    NameObject,
    NumberObject,
    TextStringObject,
)

from core import files_for_tests as made

NAMES = {
    "climbs out": "../evil.xml",
    "climbs out inside": "word/../../evil.xml",
    "absolute": "/etc/passwd",
    "drive": "C:/evil.xml",
    "backslash": "word\\evil.xml",
    "control": "word/a\x07.xml",
    "zero": "word/a\x00.xml",
    "empty part": "word//a.xml",
}


@pytest.mark.parametrize("data", [made.word(), made.small_word()], ids=["real", "smallest"])
def test_a_word_file_is_accepted(data: bytes) -> None:
    check_word(data)


XLSX = made.archive({"[Content_Types].xml": b"<Types/>", "xl/workbook.xml": b"<x/>"})


def test_a_chart_an_equation_and_a_drawing_are_accepted() -> None:
    check_word(
        made.small_word(
            {
                "word/embeddings/Microsoft_Excel_Worksheet.xlsx": XLSX,
                "word/embeddings/oleObject1.bin": made.OLE + b"\0" * 600,
                "word/media/image1.emz": gzip.compress(b"drawing" * 100),
            }
        )
    )


TEMPLATE = made.WORD.replace("document.main", "template.main")
REFUSED = {
    "text": (b"just words", "wrong_type"),
    "pdf called word": (made.pdf(), "wrong_type"),
    "another archive": (made.archive({"a.txt": b"a"}), "wrong_type"),
    "a workbook": (XLSX, "wrong_type"),
    "a template": (made.small_word(kind=TEMPLATE), "wrong_type"),
    "old word": (made.OLE + b"\0" * 600, "old_word"),
    "password": (made.locked_word(), "encrypted"),
    "encrypted part": (made.with_encrypted_part(), "encrypted"),
    "macro part": (made.small_word({"word/vbaProject.bin": b"x"}), "macros"),
    "macro type": (
        made.small_word(kind="application/vnd.ms-word.document.macroEnabled.main+xml"),
        "macros",
    ),
    "macro in an old object": (
        made.small_word(
            {"word/embeddings/o.bin": made.OLE + "_VBA_PROJECT".encode("utf-16-le") + b"\0" * 99}
        ),
        "macros",
    ),
    "macro in a workbook inside": (
        made.small_word(
            {
                "word/embeddings/a.xlsx": made.archive(
                    {"[Content_Types].xml": b"<Types/>", "xl/vbaProject.bin": b"x"}
                )
            }
        ),
        "macros",
    ),
    "too many parts": (made.many_parts(5001), "bomb"),
    "small then huge": (made.bomb(), "bomb"),
    "zip inside": (made.small_word({"word/a.zip": made.archive({"a": b"a"})}), "nested"),
    "zip with a false name": (
        made.small_word({"word/media/a.png": made.archive({"a": b"a"})}),
        "nested",
    ),
    "gzip inside": (made.small_word({"word/a.bin": gzip.compress(b"a")}), "nested"),
    "drawing bomb": (
        made.small_word({"word/media/a.emz": gzip.compress(b"\0" * (30 * 1024 * 1024))}),
        "bomb",
    ),
    "archive in a workbook": (
        made.small_word(
            {
                "word/embeddings/a.xlsx": made.archive(
                    {"[Content_Types].xml": b"<Types/>", "xl/embeddings/b.xlsx": XLSX}
                )
            }
        ),
        "nested",
    ),
    "cut short": (made.word()[:-40], "broken"),
    "words after the end": (made.word() + b"more", "broken"),
    "program in front": (b"MZ" + made.word(), "wrong_type"),
    "xml with entities": (
        made.archive(
            {
                "[Content_Types].xml": b'<!DOCTYPE a [<!ENTITY b "c">]>'
                + made.TYPES.format(made.WORD).encode().split(b"?>")[1],
                "word/document.xml": b"<w/>",
            }
        ),
        "broken",
    ),
    **{f"name: {k}": (made.small_word({v: b"x"}), "names") for k, v in NAMES.items()},
}


@pytest.mark.parametrize(("data", "reason"), REFUSED.values(), ids=REFUSED.keys())
def test_a_bad_word_file_is_refused(data: bytes, reason: str) -> None:
    with pytest.raises(Refused) as got:
        check_word(data)
    assert got.value.reason == reason


RELS = (
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="r1" Type="http://x/relationships/{}" Target="{}" TargetMode="{}"/>'
    "</Relationships>"
)


def linked(kind: str, target: str, mode: str = "External") -> bytes:
    return made.small_word(
        {
            "word/settings.xml": b"<s/>",
            "word/_rels/settings.xml.rels": RELS.format(kind, target, mode).encode(),
        }
    )


@pytest.mark.parametrize(
    ("kind", "target"),
    [
        ("hyperlink", "https://www.udsm.ac.tz/"),
        ("hyperlink", "mailto:amina@example.com"),
        ("image", "https://example.com/logo.png"),
        ("attachedTemplate", "file:///C:\\Users\\Amina\\Templates\\Thesis%20UDSM.dotx"),
        ("attachedTemplate", "D:/Thesis.dotx"),
        ("attachedTemplate", "Thesis.dotx"),
        ("oleObject", "file:///C:/Data/results.xlsx"),
        ("attachedTemplate", "file:///Users/amina/Templates/Thesis.dotx"),
        ("attachedTemplate", "file://localhost/Users/amina/Thesis.dotx"),
        ("attachedTemplate", "/Users/amina/Thesis.dotx"),
    ],
)
def test_ordinary_links_are_accepted(kind: str, target: str) -> None:
    check_word(linked(kind, target))


@pytest.mark.parametrize(
    ("kind", "target"),
    [
        ("attachedTemplate", "https://evil.example/a.dotm"),
        ("attachedTemplate", " HTTP://evil.example/a.dotm"),
        ("attachedTemplate", "file://evil.example/a.dotm"),
        ("attachedTemplate", "file:////evil.example/a.dotm"),
        ("attachedTemplate", "\\\\evil.example\\a.dotm"),
        ("attachedTemplate", " \\\\evil.example\\a.dotm"),
        ("attachedTemplate", "%5C%5Cevil.example%5Ca.dotm"),
        ("attachedTemplate", "//evil.example/a.dotm"),
        ("oleObject", "mhtml:http://evil.example/a.html!x"),
        ("frame", "https://evil.example/"),
        ("subDocument", "https://evil.example/a.docx"),
        ("image", "\\\\evil.example\\a.png"),
        ("hyperlink", "\\\\evil.example\\a"),
        ("hyperlink", "file://evil.example/a"),
        ("attachedTemplate", "ht\ttps://evil.example/a.dotm"),
        ("aFChunk", "page.html"),
    ],
)
def test_a_file_that_loads_from_elsewhere_is_refused(kind: str, target: str) -> None:
    inside = made.archive(
        {
            "[Content_Types].xml": b"<Types/>",
            "xl/_rels/workbook.xml.rels": RELS.format(kind, target, "external").encode(),
        }
    )
    for data in (linked(kind, target), made.small_word({"word/embeddings/a.xlsx": inside})):
        with pytest.raises(Refused) as got:
            check_word(data)
        assert got.value.reason == "remote"


def text(inside: str) -> bytes:
    spaces = f'xmlns:w="{check_file.WORDS[0]}" xmlns:r="r" xmlns:x="x" xmlns:y="y"'
    return made.small_word({"word/footnotes.xml": f"<w:p {spaces}>{inside}</w:p>".encode()})


def field(*codes: str) -> str:
    """Word often cuts one command into several pieces."""
    pieces = "".join(f"<w:r><w:instrText>{c}</w:instrText></w:r>" for c in codes)
    return (
        f'<w:fldChar w:fldCharType="begin"/>{pieces}<w:fldChar w:fldCharType="separate"/>'
        '<w:t>DDEAUTO is a word</w:t><w:fldChar w:fldCharType="end"/>'
    )


@pytest.mark.parametrize(
    "inside",
    [
        field(" PAGE "),
        field(' TOC \\o "1-3" \\h '),
        field(' INCLUDEPICTURE "https://example.com/a.png" \\* MERGEFORMATINET '),
        field(' HYPERLINK "https://www.udsm.ac.tz/" \\l "top" '),
        field(' LINK Excel.Sheet.12 "C:\\\\Data\\\\a.xlsx" "Sheet1!R1C1:R5C4" \\a \\f 5 '),
        field(" IF </w:instrText></w:r>" + field(" PAGE ") + "<w:r><w:instrText> = 1 "),
        field(" = </w:instrText></w:r>" + field(" PAGE ") + "<w:r><w:instrText> - 1 "),
        f"<x:Choice>{field(' PAGE ')}</x:Choice><x:Fallback>{field(' PAGE ')}</x:Fallback>",
        "<w:t>DDEAUTO</w:t>",
    ],
)
def test_ordinary_fields_are_accepted(inside: str) -> None:
    check_word(text(inside))


@pytest.mark.parametrize(
    "inside",
    [
        field(' DDEAUTO c:\\\\windows\\\\system32\\\\cmd.exe "/k" '),
        field(" DD", "EAU", "TO x y "),
        field("dde x y"),
        field('DDE"x" y'),
        field('DD</w:instrText><x:fldChar w:fldCharType="separate"/><w:instrText>E x y'),
        field("DD</w:instrText><x:instrText>zz</x:instrText><w:instrText>E x y"),
        field("DD</w:instrText><w:delInstrText>zz</w:delInstrText><w:instrText>E x y"),
        field("</w:instrText><w:delInstrText>DDE x y</w:delInstrText><w:instrText>"),
        field("DD<x:Choice><w:instrText>zz</w:instrText></x:Choice>E x y")
        .replace("DD<x:Choice>", "DD</w:instrText><x:Choice>")
        .replace("</x:Choice>E", "</x:Choice><w:instrText>E"),
        '<w:fldChar w:fldCharType="begin"/><w:instrText> INCLUDETEXT </w:instrText>'
        '<w:fldSimple w:instr="QUOTE 104"/><w:fldChar w:fldCharType="end"/>',
        '<w:fldChar w:fldCharType="begin"/><w:fldSimple w:instr="QUOTE 68"/>'
        '<w:instrText> x y</w:instrText><w:fldChar w:fldCharType="end"/>',
        '<w:fldSimple x:instr="PAGE" w:instr="DDE x y" y:instr="PAGE"/>',
        '<w:fldChar w:fldCharType="begin"/>'
        + field(" QUOTE 68 ")
        + "<w:instrText> x y</w:instrText>",
        field(' HYPERLINK "%5C%5Cevil.example%5Ca" '),
        field(" INCLUDETEXT \\c\\\\evil.example\\a "),
        field("DD</w:instrText><w:t>x</w:t><w:instrText>E x y"),
        '<w:fldSimple w:instr=" DDE x y "/>',
        '<w:fldChar w:fldCharType="begin"/><w:instrText>DDE x y</w:instrText>',
        field(' INCLUDETEXT "https://evil.example/a.docx" '),
        field(' INCLUDEPICTURE "\\\\\\\\evil.example\\\\a.png" '),
        field(" INCLUDEPICTURE \\\\\\\\evil.example\\\\a.png "),
        field(' INCLUDEPICTURE "\\\\evil.example\\a.png" '),
        field(' LINK Word.Document.8 "http://evil.example/a.doc" '),
        field(' HYPERLINK "file://evil.example/a" '),
        '<w:fldChar w:fldCharType="begin"/><w:instrText>INCLUDETEXT </w:instrText>'
        + field(" QUOTE 104 116 ")
        + '<w:fldChar w:fldCharType="end"/>',
        '<w:altChunk r:id="r1"/>',
        '<w:subDoc r:id="r1"/>',
    ],
)
def test_a_field_that_loads_from_elsewhere_is_refused(inside: str) -> None:
    with pytest.raises(Refused) as got:
        check_word(text(inside))
    assert got.value.reason == "remote"


def test_a_link_to_click_cannot_be_opened_as_a_template() -> None:
    parts = {
        "word/_rels/settings.xml.rels": RELS.format(
            "hyperlink", "https://evil.example/a.dotm", "External"
        ).encode(),
        "word/settings.xml": b'<w:s xmlns:w="w" xmlns:r="r" xmlns:q="q">'
        b'<w:attachedTemplate r:id="r1" q:id="r9"/></w:s>',
    }
    with pytest.raises(Refused) as got:
        check_word(made.small_word(parts))
    assert got.value.reason == "remote"


def test_a_list_of_links_must_say_whose_it_is() -> None:
    links = RELS.format("hyperlink", "https://example.com/", "External").encode()
    for name, reason in (
        ("word/document.xml.rels", "names"),
        ("word/_rels/other.dat.rels", "remote"),
    ):
        with pytest.raises(Refused) as got:
            check_word(made.small_word({name: links}))
        assert got.value.reason == reason


def test_a_word_part_must_be_called_xml() -> None:
    types = made.TYPES.format(made.WORD).replace("/word/document.xml", "/word/document.dat")
    with pytest.raises(Refused) as got:
        check_word(made.small_word({"[Content_Types].xml": types.encode()}))
    assert got.value.reason == "names"


@pytest.mark.parametrize("checksum", [zlib.crc32(b"word/plain.xml"), 0])
def test_a_part_with_a_second_name_is_refused(checksum: int) -> None:
    """Python skips a second name with a wrong checksum. Another program may not."""
    info = zipfile.ZipInfo("word/plain.xml")
    second = b"\x01" + checksum.to_bytes(4, "little") + b"word/other.xml"
    info.extra = b"\x75\x70" + len(second).to_bytes(2, "little") + second
    with pytest.raises(Refused) as got:
        check_word(_with(info))
    assert got.value.reason == "names"


def test_the_same_name_twice_and_a_link_are_refused() -> None:
    twice = made.small_word({"WORD/Document.xml": b"<other/>"})
    link = zipfile.ZipInfo("word/link")
    link.external_attr = 0o120777 << 16
    for data in (twice, _with(link)):
        with pytest.raises(Refused) as got:
            check_word(data)
        assert got.value.reason == "names"


def _with(info: zipfile.ZipInfo) -> bytes:
    out = io.BytesIO(made.small_word())
    with zipfile.ZipFile(out, "a") as z:
        z.writestr(info, "/etc/passwd")
    return out.getvalue()


def test_a_part_that_lies_about_its_size_is_refused() -> None:
    data = bytearray(made.small_word({"word/a.xml": b"a" * 1000}))
    at = data.rfind(b"PK\x01\x02")
    data[at + 24 : at + 28] = (10).to_bytes(4, "little")
    with pytest.raises(Refused, match="broken"):
        check_word(bytes(data))


def test_the_total_is_limited_even_when_each_part_is_small(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(check_file, "MOST_UNPACKED", 3000)
    parts = {f"word/{n}.bin": b"a" * 1000 for n in range(2)}
    check_word(made.small_word(parts))
    with pytest.raises(Refused, match="bomb"):
        check_word(made.small_word(parts | {"word/3.bin": b"a" * 1000}))


def test_a_small_file_cannot_unpack_to_a_huge_one() -> None:
    parts = {f"word/{n}.bin": bytes(9 * check_file.MB) for n in range(5)}
    check_word(made.small_word(parts))
    with pytest.raises(Refused, match="bomb"):
        check_word(made.small_word(parts | {"word/6.bin": bytes(9 * check_file.MB)}))


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (b"MZ\x90", "nested"),
        (b"\x7fELF", "nested"),
        (made.OLE + "_vba_Project".encode("utf-16-le"), "macros"),
        (made.OLE + "EncryptedPackage".encode("utf-16-le"), "encrypted"),
    ],
)
def test_programs_and_locked_parts_are_refused(content: bytes, reason: str) -> None:
    with pytest.raises(Refused, match=reason):
        check_word(made.small_word({"word/a.bin": content}))


def test_nothing_hides_between_the_parts() -> None:
    good = made.small_word()
    second = good.find(b"PK\x03\x04", 4)
    list_at = good.find(b"PK\x01\x02")
    end = good.rfind(b"PK\x05\x06")

    def push(at: int, *, entry: int | None, start: int = 5) -> bytes:
        """Adds 5 bytes at one place, and corrects the addresses after it."""
        data = bytearray(good)
        if entry is not None:
            old = int.from_bytes(data[entry + 42 : entry + 46], "little")
            data[entry + 42 : entry + 46] = (old + 5).to_bytes(4, "little")
        data[end + 16 : end + 20] = (list_at + start).to_bytes(4, "little")
        return bytes(data[:at] + b"extra" + data[at:])

    last = good.find(b"PK\x01\x02", list_at + 4)
    check_word(good)
    for data in (
        push(second, entry=last),
        push(list_at, entry=None),
        push(end, entry=None, start=0),
    ):
        with pytest.raises(Refused, match="broken"):
            check_word(data)


def test_a_stream_that_gives_its_size_afterwards_is_accepted() -> None:
    class Pipe(io.RawIOBase):
        """Cannot go back, so the size is written after each part."""

        def __init__(self) -> None:
            self.data = b""

        def writable(self) -> bool:
            return True

        def write(self, b: Any) -> int:
            self.data += bytes(b)
            return len(b)

    pipe = Pipe()
    with zipfile.ZipFile(io.BytesIO(made.small_word())) as old, zipfile.ZipFile(pipe, "w") as new:
        for name in old.namelist():
            new.writestr(name, old.read(name))
    check_word(pipe.data)


def _list(folder: Path, name: str, made_at: float) -> None:
    header = f"ClamAV-VDB:01 Jan 2026 07-00 +0000:1:2:90:sum:sign:builder:{int(made_at)}"
    (folder / name).write_bytes(header.ljust(512).encode() + b"rest")


def test_the_virus_list_must_be_there_and_be_new(tmp_path: Path) -> None:
    now, day = time.time(), 86400
    assert not definitions_are_fresh(tmp_path, now)
    _list(tmp_path, "daily.cvd", now - 6.9 * day)
    assert not definitions_are_fresh(tmp_path, now), "The main list is missing"
    _list(tmp_path, "main.cvd", now - 300 * day)
    assert definitions_are_fresh(tmp_path, now)
    _list(tmp_path, "daily.cvd", now - 7.1 * day)
    assert not definitions_are_fresh(tmp_path, now)
    _list(tmp_path, "daily.cvd", now + 2 * day)
    assert not definitions_are_fresh(tmp_path, now), "A date in the future proves nothing"
    (tmp_path / "daily.cvd").write_bytes(b"not a list")
    assert not definitions_are_fresh(tmp_path, now)
    _list(tmp_path, "daily.cld", now)
    assert definitions_are_fresh(tmp_path, now), "The newer of two lists counts"


def _pdf(change: Callable[[PdfWriter], object]) -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(200, 200)
    change(writer)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def _link(action: str, **other: str) -> Callable[[PdfWriter], object]:
    """A place on the page to click."""
    entries = {NameObject("/S"): NameObject(f"/{action}")}
    entries |= {NameObject(f"/{k}"): TextStringObject(v) for k, v in other.items()}
    note = {
        NameObject("/Type"): NameObject("/Annot"),
        NameObject("/Subtype"): NameObject("/Link"),
        NameObject("/Rect"): ArrayObject([NumberObject(n) for n in (0, 0, 9, 9)]),
        NameObject("/A"): DictionaryObject(entries),
    }
    return lambda w: w.pages[0].__setitem__(
        NameObject("/Annots"), ArrayObject([DictionaryObject(note)])
    )


def _raw_link(place: bytes) -> Callable[[PdfWriter], object]:
    """The bytes exactly as given, as pypdf would choose how to write the words."""
    entries = {NameObject("/S"): NameObject("/GoToR"), NameObject("/F"): ByteStringObject(place)}
    return lambda w: w.root_object.__setitem__(NameObject("/OpenAction"), DictionaryObject(entries))


def _site(base: bytes) -> Callable[[PdfWriter], object]:
    """The address that every short web address in the file is added to."""
    entries = {NameObject("/Base"): ByteStringObject(base)}
    return lambda w: w.root_object.__setitem__(NameObject("/URI"), DictionaryObject(entries))


def _indirect(writer: PdfWriter) -> None:
    """The name of the action stands somewhere else in the file."""
    name = writer._add_object(NameObject("/Launch"))  # pyright: ignore[reportPrivateUsage]
    action = DictionaryObject({NameObject("/S"): name})
    writer.root_object[NameObject("/OpenAction")] = action


PDFS: list[tuple[Callable[[PdfWriter], object], bool]] = [
    (lambda _: None, False),
    (_link("URI", URI="https://www.udsm.ac.tz/"), False),
    (_link("GoToR", F="other.pdf"), False),
    (_link("GoToR", F="\\\\evil.example\\a.pdf"), True),
    (_link("URI", URI="file://evil.example/a"), True),
    (_link("GoToR", UF="\\\\evil.example\\\u0151"), True),
    (_link("GoToR", F="/evil.example/share/a.pdf"), True),
    (_link("GoToR", UF="\\evil.example\\a.pdf"), True),
    (_link("GoToR", F="folder/other.pdf"), False),
    (_link("URI", URI="/page/on/the/same/site"), False),
    (_link("GoToR", F="\u200b\\\\evil.example\\a.pdf"), True),
    (_raw_link(b"\xef\xbb\xbf\\\\evil.example\\a.pdf"), True),
    (_raw_link(b"\xef\xbb\xbfother.pdf"), False),
    (_site(b"file://evil.example/"), True),
    (_site(b"https://www.udsm.ac.tz/"), False),
    (_indirect, True),
    (_link("Launch", F="cmd.exe"), True),
    (_link("SubmitForm", F="https://evil.example/"), True),
    (_link("JavaScript"), True),
    (_link("Other", JS="app.alert(1)"), True),
    (lambda w: w.add_open_action(JavaScript("app.alert(1)")), True),
    (lambda w: w.add_attachment("a.txt", b"hello"), True),
]


@pytest.mark.parametrize(("change", "active"), PDFS)
def test_a_pdf_that_runs_something_is_found(
    change: Callable[[PdfWriter], object], active: bool, tmp_path: Path
) -> None:
    path = tmp_path / "a.pdf"
    path.write_bytes(_pdf(change))
    assert check_file._is_active(path) == active  # pyright: ignore[reportPrivateUsage]


LAUNCH = b"<</S/Launch/F(cmd.exe)>>"


def _listed(objects: dict[int, bytes], ranges: list[tuple[int, int]], size: bytes) -> bytes:
    """A PDF whose list of objects is a stream, written by hand so that it can lie."""
    out, places = b"%PDF-1.5\n", dict[int, int]()
    for id, body in objects.items():
        places[id] = len(out)
        out += b"%d 0 obj\n%s\nendobj\n" % (id, body)
    rows = b"".join(
        (b"\x01" + places[id].to_bytes(4, "big") if id in places else b"\0" * 5) + b"\0"
        for start, count in ranges
        for id in range(start, start + count)
    )
    index = b" ".join(b"%d %d" % r for r in ranges)
    head = b"<</Type/XRef/Root 1 0 R%s/W[1 4 1]/Index[%s]/Length %d>>" % (size, index, len(rows))
    start = len(out)
    out += b"900 0 obj\n%s\nstream\n%s\nendstream\nendobj\n" % (head, rows)
    return out + b"startxref\n%d\n%%%%EOF\n" % start


CATALOG = b"<</Type/Catalog/Pages 2 0 R/OpenAction 500 0 R>>"
PAGES = b"<</Type/Pages/Kids[]/Count 0>>"


@pytest.mark.parametrize(
    ("root", "action", "ranges", "size", "result"),
    [
        (CATALOG, b"<</S/GoTo>>", [(0, 3), (500, 1)], b"/Size 501", False),
        (CATALOG, LAUNCH, [(0, 3), (500, 1)], b"/Size 501", True),
        # The size leaves the action out, and nothing points to it, but the list holds it.
        (b"<</Type/Catalog/Pages 2 0 R>>", LAUNCH, [(0, 3), (500, 1)], b"/Size 3", True),
        (CATALOG, b"<</S/GoTo>>", [(0, 3), (500, 1)], b"/Size 1000001", "broken"),
        (CATALOG, b"<</S/GoTo>>", [(0, 3), (500, 9000000)], b"/Size 501", "broken"),
        (CATALOG, b"<</S/GoTo>>", [(0, 3), (500, 1)], b"/Size (9)", "broken"),
    ],
)
def test_a_list_of_objects_can_not_hide_one(
    *,
    root: bytes,
    action: bytes,
    ranges: list[tuple[int, int]],
    size: bytes,
    result: bool | str,
    tmp_path: Path,
) -> None:
    path = tmp_path / "a.pdf"
    written = [r if r[1] < 1000 else (r[0], 1) for r in ranges]
    data = _listed({1: root, 2: PAGES, 500: action}, written, size)
    path.write_bytes(data.replace(b"500 1]", b"500 %d]" % ranges[-1][1]))
    if isinstance(result, str):
        with pytest.raises(check_file.Refused, match=result):
            check_file._is_active(path)  # pyright: ignore[reportPrivateUsage]
    else:
        assert check_file._is_active(path) == result  # pyright: ignore[reportPrivateUsage]


BOX = b"\0\0\0\x18ftyp"
RECORDED = {
    "jpeg": b"\xff\xd8\xff\xe0",
    "png": b"\x89PNG\r\n\x1a\n",
    "webp": b"RIFF\0\0\0\0WEBPVP8 ",
    "heic": BOX + b"heic",
    "m4a": BOX + b"M4A ",
    "3gp": BOX + b"3gp4",
    "mp3": b"ID3\x03",
    "wav": b"RIFF\0\0\0\0WAVEfmt ",
    "ogg": b"OggS\0",
    "amr": b"#!AMR\n",
}


@pytest.mark.parametrize("kind", RECORDED)
def test_what_a_phone_recorded_is_told_apart(kind: str) -> None:
    for other, data in RECORDED.items():
        if other == kind:
            check_file.check_media(kind, data)
        else:
            with pytest.raises(Refused, match="wrong_type"):
                check_file.check_media(kind, data)
    for data in (b"", b"MZ\x90\0", b"<html>", made.pdf(), made.word(), b"\0\0\0\x18ftyp"):
        with pytest.raises(Refused, match="wrong_type"):
            check_file.check_media(kind, data)
