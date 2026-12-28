"""Small PDF files written by hand, so that a test knows where each word stands."""

import io
from dataclasses import dataclass, field

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 595, 842
FONTS = {"normal": "Helvetica", "bold": "Helvetica-Bold", "italic": "Helvetica-Oblique"}


@dataclass
class Page:
    """Places are in points from the top left corner. `y` is the line that the letters stand on."""

    width: int = WIDTH
    height: int = HEIGHT
    rotate: int = 0
    drawn: list[str] = field(default_factory=list[str])
    images: list[bytes] = field(default_factory=list[bytes])
    notes: list[str] = field(default_factory=list[str])

    def text(
        self, x: float, y: float, words: str, size: float = 12, font: str = "normal", mode: int = 0
    ) -> "Page":
        safe = words.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
        name = list(FONTS).index(font)
        self.drawn.append(
            f"BT {mode} Tr /F{name} {size} Tf {x} {self.height - y} Td ({safe}) Tj ET"
        )
        return self

    def lines(self, x: float, y: float, *rows: str, step: float = 14, font: str = "normal"):
        for n, row in enumerate(rows):
            self.text(x, y + n * step, row, font=font)
        return self

    def rule(self, x0: float, y0: float, x1: float, y1: float) -> "Page":
        self.drawn.append(f"{x0} {self.height - y0} m {x1} {self.height - y1} l S")
        return self

    def grid(self, xs: list[float], ys: list[float]) -> "Page":
        for y in ys:
            self.rule(xs[0], y, xs[-1], y)
        for x in xs:
            self.rule(x, ys[0], x, ys[-1])
        return self

    def picture(self, image: Image.Image, x: float, y: float, wide: float, high: float) -> "Page":
        out = io.BytesIO()
        image.convert("RGB").save(out, "JPEG", quality=92)
        head = (
            f"/Type /XObject /Subtype /Image /Width {image.width} /Height {image.height} "
            "/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode"
        )
        self.images.append(_stream(head, out.getvalue()))
        name = f"/I{len(self.images) - 1}"
        self.drawn.append(f"q {wide} 0 0 {high} {x} {self.height - y - high} cm {name} Do Q")
        return self

    def note(self, kind: str) -> "Page":
        self.notes.append(f"<< /Type /Annot /Subtype /{kind} /Rect [10 10 30 30] /Contents (x) >>")
        return self


def _stream(head: str, data: bytes) -> bytes:
    return f"<< {head} /Length {len(data)} >>\nstream\n".encode() + data + b"\nendstream"


def pdf(*pages: Page) -> bytes:
    parts: list[bytes] = [b"<< /Type /Catalog /Pages 2 0 R >>", b""]
    fonts = ""
    for n, name in enumerate(FONTS.values()):
        parts.append(
            f"<< /Type /Font /Subtype /Type1 /BaseFont /{name} "
            "/Encoding /WinAnsiEncoding >>".encode()
        )
        fonts += f"/F{n} {len(parts)} 0 R "
    kids: list[str] = []
    for page in pages:
        images = ""
        for n, image in enumerate(page.images):
            parts.append(image)
            images += f"/I{n} {len(parts)} 0 R "
        parts.append(_stream("", "\n".join(page.drawn).encode("cp1252")))
        parts.append(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {page.width} {page.height}] "
                f"/Rotate {page.rotate} /Contents {len(parts)} 0 R "
                f"/Annots [{' '.join(page.notes)}] "
                f"/Resources << /Font << {fonts}>> /XObject << {images}>> >> >>"
            ).encode()
        )
        kids.append(f"{len(parts)} 0 R")
    parts[1] = f"<< /Type /Pages /Count {len(kids)} /Kids [{' '.join(kids)}] >>".encode()
    out, places = b"%PDF-1.7\n", list[int]()
    for n, part in enumerate(parts, 1):
        places.append(len(out))
        out += f"{n} 0 obj\n".encode() + part + b"\nendobj\n"
    table = "".join(f"{place:010} 00000 n \n" for place in places)
    return (
        out
        + f"xref\n0 {len(parts) + 1}\n0000000000 65535 f \n{table}".encode()
        + f"trailer\n<< /Size {len(parts) + 1} /Root 1 0 R >>\n".encode()
        + f"startxref\n{len(out)}\n%%EOF".encode()
    )


def scan(*rows: str, size: int = 50, faint: int | None = None) -> Image.Image:
    """An A4 page at 300 dots an inch, as a scanner would see it."""
    image = Image.new("L", (2480, 3508), 255)
    draw, font = ImageDraw.Draw(image), ImageFont.load_default(size)
    for n, row in enumerate(rows):
        ink = 205 if n == faint else 0
        draw.text((300, 350 + n * size * 2), row, fill=ink, font=font)
    return image
