"""Small good and bad files, made in memory. The virus test text never touches the disk."""

import io
import struct
import warnings
import zipfile
from collections.abc import Mapping

from docx import Document
from pypdf import PdfWriter

# The harmless text that every virus scanner reports. In pieces, so that no scanner stops on this.
EICAR = "".join(
    ["X5O!P%@AP[4", "\\PZX54(P^)7CC)7}$", "EICAR-STAND", "ARD-ANTIVIRUS-", "TEST-FILE!$H+H*"]
).encode()
OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
TYPES = (
    '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/'
    'content-types"><Override PartName="/word/document.xml" ContentType="{}"/></Types>'
)


def word(text: str = "Maji safi kijijini") -> bytes:
    """Made by python-docx, so it has every part that a real one has."""
    document = Document()
    document.add_heading("Chapter One", 1)
    document.add_paragraph(text)
    out = io.BytesIO()
    document.save(out)
    return out.getvalue()


def archive(parts: Mapping[str, bytes], method: int = zipfile.ZIP_DEFLATED) -> bytes:
    out = io.BytesIO()
    with warnings.catch_warnings(), zipfile.ZipFile(out, "w", method) as z:
        warnings.simplefilter("ignore")
        for name, content in parts.items():
            info = zipfile.ZipInfo("x")
            info.filename = name  # ZipInfo would tidy a hostile name.
            info.compress_type = method
            z.writestr(info, content)
    return out.getvalue()


def small_word(extra: Mapping[str, bytes] | None = None, kind: str = WORD) -> bytes:
    """The least that counts as a Word file, with other parts added."""
    parts = {"[Content_Types].xml": TYPES.format(kind).encode(), "word/document.xml": b"<w/>"}
    return archive(parts | dict(extra or {}))


def pdf(password: str = "", pages: int = 1, owner_password: str = "") -> bytes:
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(200, 200)
    if password or owner_password:
        writer.encrypt(password, owner_password or password, algorithm="RC4-128")
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def locked_word() -> bytes:
    """Word keeps a file with a password in the older OLE container."""
    return OLE + b"\0" * 1016 + "EncryptedPackage".encode("utf-16-le") + b"\0" * 480


def with_encrypted_part() -> bytes:
    """Sets the "encrypted" mark on each part in the archive's own list."""
    data = bytearray(small_word())
    at = data.find(b"PK\x01\x02")
    while at >= 0:
        flags = struct.unpack_from("<H", data, at + 8)[0]
        struct.pack_into("<H", data, at + 8, flags | 1)
        at = data.find(b"PK\x01\x02", at + 4)
    return bytes(data)


def many_parts(count: int) -> bytes:
    return small_word({f"word/p{n}.xml": b"" for n in range(count)})


def bomb(megabytes: int = 200) -> bytes:
    return small_word({"word/media/a.xml": b"\0" * (megabytes * 1024 * 1024)})
