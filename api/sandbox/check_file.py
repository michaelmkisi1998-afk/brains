"""Decides whether an uploaded file is safe to keep. Runs only inside the sandbox image.

    python3 -I check_file.py docx|pdf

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

    def __init__(self) -> None:
        self.used = 0

    def spend(self, new: int, unpacked: int, packed: int) -> None:
        self.used += new
        if self.used > MOST_UNPACKED:
            raise Refused("bomb")
        if unpacked > SMALL and unpacked > MOST_RATIO * max(packed, 1):
            raise Refused("bomb")


def check_word(data: bytes) -> None:
    if data.startswith(OLE):
        raise Refused("encrypted" if _utf16("EncryptedPackage") in data else "old_word")
    if not data.startswith(b"PK\x03\x04"):
        raise Refused("wrong_type")
    names, types = _check_archive(data, Budget(), inside=False)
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
            for part in parts:
                content = _read(archive, part, budget)
                if part.filename == "[Content_Types].xml":
                    types = _types(content)
                _check_part(part.filename.lower(), content, budget, inside=inside)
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
    if len(parts) != count or not parts or min(p.header_offset for p in parts) != 0:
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

    def element(values: dict[str, str]) -> None:
        kind = values.get("ContentType", "")
        if "macroenabled" in kind.lower() or "vbaproject" in kind.lower():
            raise Refused("macros")
        found[values.get("PartName", f"*{len(found)}")] = kind

    _each_element(xml, element)
    return found


def _check_links(xml: bytes) -> None:
    """Word opens some linked things by itself, such as a template, and one may hold macros.

    A web address to click and a picture on a website cannot. A template on the writer's own
    computer is common, and means nothing on any other computer.
    """

    def element(values: dict[str, str]) -> None:
        if values.get("TargetMode", "").strip().lower() != "external":
            return
        kind = values.get("Type", "").rsplit("/", 1)[-1]
        target = unquote(values.get("Target", "")).strip()
        on_website = re.match(r"https?://", target, re.IGNORECASE)
        if kind == "hyperlink" or (kind == "image" and on_website):
            return
        on_drive = re.match(r"(file:///)?[a-z]:[\\/]", target, re.IGNORECASE)
        beside_it = ":" not in target and not target.startswith(("/", "\\"))
        if not (on_drive or beside_it):
            raise Refused("remote")

    _each_element(xml, element)


def _each_element(xml: bytes, look: Callable[[dict[str, str]], None]) -> None:
    """Office files never define their own XML words, so refuse that."""

    def element(_: str, values: dict[str, str]) -> None:
        look(values)

    def doctype(*_: Any) -> None:
        raise Refused("broken")

    parser = expat.ParserCreate()
    parser.StartElementHandler = element
    parser.StartDoctypeDeclHandler = doctype
    try:
        parser.Parse(xml, True)
    except expat.ExpatError as error:
        raise Refused("broken") from error


def _check_part(name: str, content: bytes, budget: Budget, *, inside: bool) -> None:
    if name.endswith(("vbaproject.bin", "vbadata.xml")):
        raise Refused("macros")
    if name.endswith(".rels"):
        _check_links(content)
    if content.startswith(OLE):
        if _utf16("_VBA_PROJECT") in content:
            raise Refused("macros")
        if _utf16("EncryptedPackage") in content:
            raise Refused("encrypted")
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
    if b"%%EOF" not in data[-2048:]:
        raise Refused("broken")
    done = _tool("pdfinfo", COPY)
    locked = [x for x in done.stdout.splitlines() if x.startswith(b"Encrypted:")]
    if b"Incorrect password" in done.stderr or any(x.split()[1:] != [b"no"] for x in locked):
        raise Refused("encrypted")
    if done.returncode != 0 or not locked:
        raise Refused("broken")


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
        {"docx": check_word, "pdf": check_pdf}[sys.argv[1]](data)
        if not definitions_are_fresh(DEFINITIONS, time.time()):
            return {"result": "no_definitions"}
        scan()
    except Refused as refused:
        return {"result": "refused", "reason": refused.reason}
    return {"result": "clean"}


if __name__ == "__main__":
    print(json.dumps(main()))
