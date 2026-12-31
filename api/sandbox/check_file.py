"""Decides whether an uploaded file is safe to keep. Runs only inside the sandbox image.

    python3 -I check_file.py docx|pdf|jpeg|png|webp|heic|m4a|3gp|mp3|wav|ogg|amr

The file comes in on stdin. One small JSON answer goes out, and it never holds words from the
file. Any other ending means that the check itself failed, so the file is not accepted.
"""

import io
import json
import re
import struct
import subprocess
import sys
import time
import unicodedata
import zipfile
import zlib
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import unquote
from xml.parsers import expat

MB = 1024 * 1024
MOST_BYTES = 50 * MB
MOST_ENTRIES = 5000
MOST_LIST = 2 * MB
MOST_OBJECTS = 1_000_000
MOST_UNPACKED = 500 * MB
MOST_RATIO = 100
SMALL = 10 * MB
"""Below this a part may shrink by any amount, as tables of repeated words do."""
OLDEST = 7 * 86400
DEFINITIONS = Path("/var/lib/clamav")
COPY = "/tmp/in"  # noqa: S108

OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
WORD = "wordprocessingml.document.main+xml"
ARCHIVES = (
    *(b"PK\x03\x04", b"PK\x05\x06", b"Rar!", b"7z\xbc\xaf\x27\x1c", b"\x1f\x8b\x08"),
    *(b"BZh", b"\xfd7zXZ", b"MSCF", b"\x28\xb5\x2f\xfd", b"LZIP"),
)
PROGRAMS = (b"MZ", b"\x7fELF")
OFFICE_INSIDE = (".xlsx", ".docx", ".pptx")
"""Word keeps the numbers behind a chart as a small workbook."""
SHRUNK_DRAWINGS = (".emz", ".wmz")


class Refused(Exception):
    """The file itself is bad, so trying again would not help."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class Budget:
    """How much one upload may unpack to, counting the files inside it."""

    def __init__(self, packed: int) -> None:
        self.used, self.packed = 0, packed

    def spend(self, new: int, unpacked: int, packed: int) -> None:
        self.used += new
        if self.used > MOST_UNPACKED or self.used > max(5 * SMALL, MOST_RATIO * self.packed):
            raise Refused("bomb")
        if unpacked > SMALL and unpacked > MOST_RATIO * max(packed, 1):
            raise Refused("bomb")


def check_word(data: bytes) -> None:
    if data.startswith(OLE):
        raise Refused("encrypted" if _utf16("EncryptedPackage") in data else "old_word")
    if not data.startswith(b"PK\x03\x04"):
        raise Refused("wrong_type")
    names, types = _check_archive(data, Budget(len(data)), inside=False)
    main = [part for part, kind in types.items() if kind.endswith(WORD)]
    if not main:
        raise Refused("wrong_type")
    if main[0].lstrip("/") not in names:
        raise Refused("broken")


def _check_archive(data: bytes, budget: Budget, *, inside: bool) -> tuple[set[str], dict[str, str]]:
    try:
        with _open(data) as archive:
            parts = archive.infolist()
            _check_names(parts)
            types: dict[str, str] = {}
            to_click: dict[str, set[str]] = {}
            opened: dict[str, set[str]] = {}
            for part in parts:
                content, name = _read(archive, part, budget), part.filename.lower()
                if part.filename == "[Content_Types].xml":
                    types = _types(content)
                elif name.endswith(".rels"):
                    to_click[_owner(name)] = _links(content)
                elif name.endswith(".xml"):
                    opened[name] = _opened(content)
                _check_part(name, content, budget, inside=inside)
            for name, ids in to_click.items():
                if ids and (name not in opened or ids & opened[name]):
                    raise Refused("remote")
            return {p.filename for p in parts}, types
    except (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, struct.error) as error:
        raise Refused("broken") from error


def _open(data: bytes) -> zipfile.ZipFile:
    """Refuses a file with anything before, after or between its parts and its list."""
    end = data.rfind(b"PK\x05\x06", max(0, len(data) - 65557))
    if end < 0:
        raise Refused("broken")
    disk, first, here, count, size, start, note = struct.unpack_from("<HHHHIIH", data, end + 4)
    if count > MOST_ENTRIES or size > MOST_LIST:
        raise Refused("bomb")
    if disk or first or here != count or start + size != end or end + 22 + note != len(data):
        raise Refused("broken")
    archive = zipfile.ZipFile(io.BytesIO(data))
    parts = archive.infolist()
    if len(parts) != count:
        raise Refused("broken")
    at, gaps = 0, (0,)
    for part in sorted(parts, key=lambda p: p.header_offset):
        if part.header_offset - at not in gaps:
            raise Refused("broken")
        name, extra = struct.unpack_from("<HH", data, part.header_offset + 26)
        at = part.header_offset + 30 + name + extra + part.compress_size
        gaps = (0, 12, 16, 20, 24) if part.flag_bits & 8 else (0,)  # Its size may follow it.
    if start - at not in gaps:
        raise Refused("broken")
    return archive


def _check_names(parts: list[zipfile.ZipInfo]) -> None:
    seen: set[str] = set()
    for part in parts:
        name = part.orig_filename
        pieces = name.removesuffix("/").split("/")
        link = (part.external_attr >> 16) & 0o170000 == 0o120000
        odd = any(ord(c) < 32 or ord(c) == 127 or c in "\\:" for c in name)
        # A part can carry a second name, and another program may use that one.
        two = part.filename != name or b"\x75\x70" in _extra_kinds(part.extra)
        if link or odd or two or len(name) > 255 or {"", ".", ".."} & set(pieces):
            raise Refused("names")
        if name.lower() in seen:
            raise Refused("names")  # Two programs could each read a different one.
        seen.add(name.lower())
        if part.flag_bits & 0x41:
            raise Refused("encrypted")


def _extra_kinds(extra: bytes) -> set[bytes]:
    kinds: set[bytes] = set()
    while len(extra) >= 4:
        kinds.add(extra[:2])
        extra = extra[4 + int.from_bytes(extra[2:4], "little") :]
    return kinds


def _read(archive: zipfile.ZipFile, part: zipfile.ZipInfo, budget: Budget) -> bytes:
    content = bytearray()
    with archive.open(part) as stream:
        while chunk := stream.read(MB):
            content += chunk
            budget.spend(len(chunk), len(content), part.compress_size)
    return bytes(content)


def _types(xml: bytes) -> dict[str, str]:
    """What each part says it is."""
    found: dict[str, str] = {}

    def element(_: str, values: dict[str, str]) -> None:
        kind = values.get("ContentType", "")
        if "macroenabled" in kind.lower() or "vbaproject" in kind.lower():
            raise Refused("macros")
        # Only parts called .xml are read for things that Word would load.
        named = values.get("PartName", "." + values.get("Extension", ""))
        word = "wordprocessingml" in kind.lower() and kind.lower().endswith("+xml")
        if word and not named.lower().endswith(".xml"):
            raise Refused("names")
        found[values.get("PartName", f"*{len(found)}")] = kind

    _each_element(xml, element)
    return found


def _owner(name: str) -> str:
    """The part whose links these are: word/_rels/document.xml.rels is about word/document.xml."""
    folder, _, file = name.rpartition("/")
    if folder.rpartition("/")[2] != "_rels":
        raise Refused("names")
    return folder.removesuffix("_rels") + file.removesuffix(".rels")


def _links(xml: bytes) -> set[str]:
    """Word opens some linked things by itself, such as a template, and one may hold macros.

    A web address to click and a picture on a website cannot, so they pass. This returns their
    IDs. A template on the writer's own computer is common, and means nothing on any other.
    """
    passed: set[str] = set()

    def element(_: str, values: dict[str, str]) -> None:
        kind = values.get("Type", "").rsplit("/", 1)[-1].lower()
        if kind == "afchunk":  # A whole web page or other file, which Word adds as it opens.
            raise Refused("remote")
        if values.get("TargetMode", "").strip().lower() != "external":
            return
        target = values.get("Target", "")
        if kind == "hyperlink" or (kind == "image" and _on_website(target)):
            if _on_network(target):
                raise Refused("remote")
            passed.add(values.get("Id", ""))
        elif _elsewhere(target):
            raise Refused("remote")

    _each_element(xml, element)
    return passed


def _tight(target: str) -> str:
    """Without spaces and unseen characters, which a reader drops and a check would trip on."""
    kept = (c for c in unquote(target) if unicodedata.category(c)[0] not in "CZ")
    return "".join(kept).lower()


def _on_website(target: str) -> bool:
    return _tight(target).startswith(("http://", "https://"))


def _on_network(target: str) -> bool:
    """A shared folder. Windows sends the reader's sign-in details to it."""
    place = _tight(target)
    if place.startswith("file:"):
        return not re.match(r"file:(///|//localhost/|/)?(?![/\\])", place)
    return bool(re.match(r"[/\\]{2}", place))


def _elsewhere(target: str) -> bool:
    named = re.match(r"[a-z][a-z0-9+.-]+:", _tight(target))  # Two letters or more: not a drive.
    return _on_network(target) or bool(named and named.group() != "file:")


OPENS = ("attachedTemplate", "OLEObject", "control", "sourceFileName", "dataSource", "src")
FIELDS = ("INCLUDEPICTURE", "INCLUDETEXT", "INCLUDE", "IMPORT", "LINK", "RD", "DATABASE")
WORDS = (
    "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "http://purl.oclc.org/ooxml/wordprocessingml/main",
)


def _opened(xml: bytes) -> set[str]:
    """Refuses fields that load something from elsewhere. Returns the links that Word opens."""
    ids: set[str] = set()
    fields: list[Field] = []
    versions: list[int] = [0]
    """Word reads only one version of some parts, so no field may run from one to another."""
    count = 0

    def element(name: str, values: dict[str, str]) -> None:
        nonlocal count
        space, _, name = name.rpartition(" ")
        if name in ("altChunk", "subDoc"):
            raise Refused("remote")
        if name in OPENS:
            ids.update(v for key, v in values.items() if key.rpartition(" ")[2] == "id")
        if name in ("Choice", "Fallback"):
            count += 1
            versions.append(count)
        if space not in WORDS:
            return
        if name == "fldSimple":
            if fields and not fields[-1].done:
                fields[-1].add_field()
            Field(0, values.get(f"{space} instr", "")).check()
        elif name == "fldChar":
            step = values.get(f"{space} fldCharType", "")
            if fields and step != "begin":
                fields[-1].same(versions[-1])
                fields[-1].check()
                if step == "end":
                    fields.pop()
            elif step == "begin":
                if fields and not fields[-1].done:
                    fields[-1].add_field()
                fields.append(Field(versions[-1]))

    def end(name: str) -> None:
        if name.rpartition(" ")[2] in ("Choice", "Fallback"):
            versions.pop()

    def words(name: str, text: str) -> None:
        space, _, name = name.rpartition(" ")
        if fields and space in WORDS and name in ("instrText", "delInstrText"):
            fields[-1].same(versions[-1])
            fields[-1].code += text
            if name == "instrText":
                fields[-1].kept += text

    _each_element(xml, element, words, end)
    for field in fields:
        field.check()
    return ids


class Field:
    """A field is a small command in the text, such as a page number or a linked picture."""

    def __init__(self, version: int, code: str = "") -> None:
        self.version, self.nested, self.done = version, False, False
        self.code = self.kept = code
        """With the words that were deleted but could be brought back, and without them."""

    def same(self, version: int) -> None:
        if version != self.version and not self.done:
            raise Refused("remote")

    def add_field(self) -> None:
        self.nested = True
        if re.fullmatch(r'[\s"\u201c\u201d]*\w*', self.kept):
            raise Refused("remote")  # The other field could write the command itself.

    def check(self) -> None:
        if not self.done:
            self.done = True
            for code in {self.code, self.kept}:
                self._check(code)

    def _check(self, code: str) -> None:
        found = re.match(r'[\s"\u201c\u201d]*([a-z]+)', code, re.IGNORECASE)
        if not found:
            return
        kind = found.group(1).upper()
        if kind.startswith("DDE"):
            raise Refused("remote")  # It starts another program.
        if kind not in (*FIELDS, "HYPERLINK"):
            return
        if self.nested:
            raise Refused("remote")  # Another field writes the address, so it cannot be read here.
        rest = code[found.end() :]
        for target in re.findall(r'[^\s"\u201c\u201d]+', rest):
            target = re.sub(r"^\\[^\\]", "", target)  # A switch, such as \\* MERGEFORMAT.
            far = _on_network(target) if kind == "HYPERLINK" else _elsewhere(target)
            if far and not (kind == "INCLUDEPICTURE" and _on_website(target)):
                raise Refused("remote")


def _each_element(
    xml: bytes,
    look: Callable[[str, dict[str, str]], None],
    words: Callable[[str, str], None] | None = None,
    leave: Callable[[str], None] | None = None,
) -> None:
    """Office files never define their own XML words, so refuse that."""
    inside: list[str] = []

    def element(name: str, values: dict[str, str]) -> None:
        inside.append(name)
        look(name, values)

    def end(name: str) -> None:
        inside.pop()
        if leave:
            leave(name)

    def text(data: str) -> None:
        if words:
            words(inside[-1], data)

    def doctype(*_: Any) -> None:
        raise Refused("broken")

    parser = expat.ParserCreate(namespace_separator=" ")
    parser.StartElementHandler = element
    parser.EndElementHandler = end
    parser.CharacterDataHandler = text
    parser.StartDoctypeDeclHandler = doctype
    try:
        parser.Parse(xml, True)
    except expat.ExpatError as error:
        raise Refused("broken") from error


def _check_part(name: str, content: bytes, budget: Budget, *, inside: bool) -> None:
    if name.endswith(("vbaproject.bin", "vbadata.xml")):
        raise Refused("macros")
    if content.startswith(OLE):
        if _utf16("_vba_project") in content.lower():
            raise Refused("macros")
        if _utf16("EncryptedPackage") in content:
            raise Refused("encrypted")
    if content.startswith(PROGRAMS):
        raise Refused("nested")
    if not (content.startswith(ARCHIVES) or content[257:262] == b"ustar"):
        return
    if inside:
        raise Refused("nested")
    if name.endswith(SHRUNK_DRAWINGS) and content.startswith(b"\x1f\x8b\x08"):
        _check_drawing(content, budget)
    elif "/embeddings/" in name and name.endswith(OFFICE_INSIDE):
        names, _ = _check_archive(content, budget, inside=True)
        if "[Content_Types].xml" not in names:
            raise Refused("nested")
    else:
        raise Refused("nested")


def _check_drawing(content: bytes, budget: Budget) -> None:
    stream, size, rest, first = zlib.decompressobj(31), 0, content, b""
    while not stream.eof:
        chunk = stream.decompress(rest, MB)
        rest = stream.unconsumed_tail
        if not chunk and not rest and not stream.eof:
            raise Refused("broken")
        size += len(chunk)
        first = first or chunk
        budget.spend(len(chunk), size, len(content))
    if stream.unused_data or first.startswith(ARCHIVES):
        raise Refused("nested")


def _utf16(text: str) -> bytes:
    return text.encode("utf-16-le")


def check_pdf(data: bytes) -> None:
    """Needs the file at COPY, for the PDF tool."""
    if not data.startswith(b"%PDF-"):
        raise Refused("wrong_type")
    end = data.rfind(b"%%EOF", -2048)
    if end < 0 or data[end + 5 :].strip(b"\0\t\n\f\r "):
        raise Refused("broken")
    done = _tool("pdfinfo", COPY)
    locked = [x for x in done.stdout.splitlines() if x.startswith(b"Encrypted:")]
    if b"Incorrect password" in done.stderr or any(x.split()[1:] != [b"no"] for x in locked):
        raise Refused("encrypted")
    if done.returncode != 0 or not locked:
        raise Refused("broken")
    # Two readers that share no code, because a file can be made to fool one of them.
    scripts, files = _tool("pdfinfo", "-js", COPY), _tool("pdfdetach", "-list", COPY)
    if scripts.returncode or files.returncode:
        raise Refused("broken")
    found = scripts.stdout.strip() or not files.stdout.startswith(b"0 embedded files")
    if found or _is_active(Path(COPY)):
        raise Refused("active")


ACTIONS = {"Launch", "JavaScript", "ImportData", "SubmitForm", "Rendition", "GoToE"}


def _words(value: bytes) -> str:
    if value.startswith((b"\xfe\xff", b"\xff\xfe")):
        return value.decode("utf-16", "replace")
    if value.startswith(b"\xef\xbb\xbf"):
        return value.decode("utf-8", "replace")
    return value.decode("latin-1")


def _far(key: str, place: bytes) -> bool:
    """PDF writes the shared folder \\\\server\\share as /server/share, with one stroke."""
    words = _words(place)
    return _on_network(words) or (key in ("F", "UF") and _tight(words).startswith(("/", "\\")))


def _numbers(document: Any) -> set[int]:
    """Every object number that the file's own lists speak of. Refuses a list that hides some."""
    found: set[int] = set()
    for part in document.xrefs:
        size = part.get_trailer().get("Size")
        if not isinstance(size, int) or not 0 < size <= MOST_OBJECTS:
            raise Refused("broken")
        ranges = [(1, size - 1), *getattr(part, "ranges", ())]
        if sum(count for _, count in ranges if count > 0) > 2 * MOST_OBJECTS:
            raise Refused("broken")
        for start, count in ranges:
            found.update(range(start, start + count))
        found.update(part.get_objids())
    return found


def _is_active(path: Path) -> bool:
    """Whether any object in the PDF runs something, or holds another file."""
    sys.path.append("/opt/packages")
    from pdfminer.pdfdocument import PDFDocument
    from pdfminer.pdfparser import PDFParser
    from pdfminer.pdftypes import PDFObjectNotFound, PDFObjRef, PDFStream, resolve1
    from pdfminer.psparser import PSLiteral

    named: set[int] = set()

    def look(thing: Any) -> bool:
        waiting = [thing]
        while waiting:
            one: Any = waiting.pop()
            if isinstance(one, PDFStream):
                one = one.attrs
            if isinstance(one, dict):
                action: Any = resolve1(one.get("S"))  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
                if isinstance(action, PSLiteral) and action.name in ACTIONS:
                    return True
                if one.keys() & {"JS", "EF", "XFA"}:  # pyright: ignore[reportUnknownMemberType]
                    return True
                for key in ("F", "UF", "URI", "Base"):
                    place: Any = resolve1(one.get(key))  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
                    if isinstance(place, bytes) and _far(key, place):
                        return True
                waiting += one.values()  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
            elif isinstance(one, list):
                waiting += one  # pyright: ignore[reportUnknownArgumentType]
            elif isinstance(one, PDFObjRef):
                named.add(one.objid)
        return False

    with path.open("rb") as file:
        try:
            document = PDFDocument(PDFParser(file))
            left, seen = _numbers(document), set[int]()
            if any(look(part.get_trailer()) for part in document.xrefs):
                return True
            while left := (left | named) - seen:
                seen |= left
                for id in left:
                    try:
                        if look(document.getobj(id)):
                            return True
                    except PDFObjectNotFound:
                        continue
        except Refused:
            raise
        except Exception as error:
            raise Refused("broken") from error
    return False


STARTS = {
    "jpeg": (b"\xff\xd8\xff",),
    "png": (b"\x89PNG\r\n\x1a\n",),
    "mp3": (b"ID3", b"\xff\xfb", b"\xff\xfa", b"\xff\xf3", b"\xff\xf2"),
    "ogg": (b"OggS",),
    "amr": (b"#!AMR",),
}
RIFF = {"webp": b"WEBP", "wav": b"WAVE"}
BRANDS = {
    "heic": (b"heic", b"heix", b"heim", b"heis", b"hevc", b"mif1", b"msf1"),
    "m4a": (b"M4A ", b"M4B ", b"mp41", b"mp42", b"isom", b"iso2", b"iso4", b"iso5", b"iso6"),
    "3gp": (b"3gp4", b"3gp5", b"3gp6", b"3gr6", b"3gs6"),
}
"""Many kinds share one box, and its first name says which one it is."""


def check_media(kind: str, data: bytes) -> None:
    """What a phone recorded is kept exactly as it came, so here it is only told apart."""
    if kind in STARTS:
        right = data.startswith(STARTS[kind])
    elif kind in RIFF:
        right = data.startswith(b"RIFF") and data[8:12] == RIFF[kind]
    else:
        right = data[4:8] == b"ftyp" and data[8:12] in BRANDS[kind]
    if not right:
        raise Refused("wrong_type")


def _tool(*command: str) -> subprocess.CompletedProcess[bytes]:
    done = subprocess.run(command, capture_output=True, check=False)  # noqa: S603
    if done.returncode < 0:
        raise RuntimeError(f"{command[0]} was stopped")  # Out of memory, for example.
    return done


def definitions_are_fresh(folder: Path, now: float) -> bool:
    """Reads the date that the list's makers wrote in it, which copying cannot change."""

    def made(name: str) -> int:
        newest = 0
        for path in (folder / f"{name}.cvd", folder / f"{name}.cld"):
            if path.exists():
                with path.open("rb") as file:
                    fields = file.read(512).split(b":")
                if fields[0] == b"ClamAV-VDB" and len(fields) > 8 and fields[8].strip().isdigit():
                    newest = max(newest, int(fields[8]))
        return newest

    return made("main") > 0 and -86400 < now - made("daily") < OLDEST


def scan() -> None:
    """ClamAV skips what is over its limits and says "clean", unless told to report it."""
    done = _tool(
        *("clamscan", f"--database={DEFINITIONS}", "--no-summary", "--stdout"),
        *("--max-filesize=600M", "--max-scansize=1500M", "--max-files=20000"),
        *("--max-scantime=0", "--alert-exceeds-max=yes", "--alert-encrypted=yes"),
        *("--alert-macros=yes", COPY),
    )
    if done.returncode == 0:
        return
    if done.returncode != 1:
        raise RuntimeError("The virus scanner failed")
    for words, reason in (
        (b"Heuristics.Limits.Exceeded", "bomb"),
        (b"Heuristics.Encrypted", "encrypted"),
        (b"ContainsMacros", "macros"),
    ):
        if words in done.stdout:
            raise Refused(reason)
    raise Refused("virus")


def main() -> dict[str, str]:
    data = sys.stdin.buffer.read(MOST_BYTES + 1)
    if len(data) > MOST_BYTES:
        raise RuntimeError("The file is over the limit")
    Path(COPY).write_bytes(data)
    try:
        kind = sys.argv[1]
        if kind in ("docx", "pdf"):
            {"docx": check_word, "pdf": check_pdf}[kind](data)
        else:
            check_media(kind, data)
        if not definitions_are_fresh(DEFINITIONS, time.time()):
            return {"result": "no_definitions"}
        scan()
    except Refused as refused:
        return {"result": "refused", "reason": refused.reason}
    return {"result": "clean"}


if __name__ == "__main__":
    print(json.dumps(main()))
