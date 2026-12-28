"""Makes every picture again, so that nothing hidden in the original can reach a browser or Word."""

import io
from typing import Any

from PIL import Image

FORMATS = ("PNG", "JPEG", "GIF", "BMP", "TIFF")
MOST_PIXELS = 60_000_000
Image.MAX_IMAGE_PIXELS = None  # Checked here instead, before anything is unpacked.
LONGEST = 2400
LARGE_PNG = 1024 * 1024
MOST_TOGETHER = 36 * 1024 * 1024
"""All pictures of one document. Base64 makes them a third larger on the way out."""


class Pictures:
    def __init__(self, most: int = MOST_TOGETHER) -> None:
        self.left = most

    def remake(self, data: bytes, crop: tuple[float, float, float, float] | None = None) -> bytes:
        """`crop` is the share cut from the left, top, right and bottom. Raises ValueError."""
        try:
            with Image.open(io.BytesIO(data), formats=FORMATS) as image:
                if image.width * image.height > MOST_PIXELS:
                    raise ValueError("Too many pixels")
                photo = image.format == "JPEG"
                if photo:
                    image.draft(None, (LONGEST, LONGEST))
                image.load()
                return self.save(_cropped(image, crop) if crop else image, photo=photo)
        except (OSError, SyntaxError, Image.DecompressionBombError, EOFError, IndexError) as error:
            raise ValueError("Not a usable picture") from error

    def save(self, image: Image.Image, *, photo: bool = False) -> bytes:
        clear = "A" in image.getbands() or "transparency" in image.info
        if clear:
            image = image.convert("RGBA")
        elif image.mode not in ("RGB", "L"):
            image = _grey(image) if image.mode.startswith("I") else image.convert("RGB")
        image.thumbnail((LONGEST, LONGEST))
        # A bare copy, without notes, places or other details that a camera adds.
        bare = Image.new(image.mode, image.size)
        bare.paste(image)
        out = b"" if photo else _write(bare, "PNG")
        if photo or (len(out) > LARGE_PNG and not clear):
            out = _write(bare, "JPEG", quality=88)
        if len(out) > self.left:
            raise ValueError("Too many pictures")
        self.left -= len(out)
        return out


def _write(image: Image.Image, format: str, **options: Any) -> bytes:
    out = io.BytesIO()
    image.save(out, format, **options)
    return out.getvalue()


def _grey(image: Image.Image) -> Image.Image:
    """Pictures with 16 bits for each dot, which Pillow would cut to white."""
    whole: Any = image.convert("I")
    return whole.point(lambda v: v / 256).convert("L")  # pyright: ignore


def _cropped(image: Image.Image, crop: tuple[float, float, float, float]) -> Image.Image:
    left, top, right, bottom = (min(max(share, 0), 1) for share in crop)
    box = (
        round(image.width * left),
        round(image.height * top),
        round(image.width * (1 - right)),
        round(image.height * (1 - bottom)),
    )
    return image.crop(box) if box[0] < box[2] and box[1] < box[3] else image
