from io import BytesIO
from typing import Any

import pytest
from PIL import Image

from sandbox.pictures import LONGEST, Pictures


def saved(image: Image.Image, format: str, **options: Any) -> bytes:
    out = BytesIO()
    image.save(out, format, **options)
    return out.getvalue()


def opened(data: bytes) -> Image.Image:
    return Image.open(BytesIO(data))


@pytest.mark.parametrize("format", ["PNG", "JPEG", "GIF", "BMP", "TIFF"])
def test_each_kind_is_made_again(format: str) -> None:
    data = saved(Image.new("RGB", (40, 20), "red"), format)
    image = opened(Pictures().remake(data))
    assert (image.format, image.size) == ("JPEG" if format == "JPEG" else "PNG", (40, 20))


def test_nothing_that_was_added_to_a_picture_survives() -> None:
    exif = Image.Exif()
    exif[0x010E] = "Taken at the home of Asha"
    data = saved(Image.new("RGB", (40, 20)), "JPEG", exif=exif, comment=b"secret") + b"<script>"
    assert b"Asha" in data
    out = Pictures().remake(data)
    assert not any(word in out for word in (b"Asha", b"secret", b"<script>"))


def test_large_pictures_become_smaller_and_giant_ones_are_refused() -> None:
    out = opened(Pictures().remake(saved(Image.new("L", (6000, 3000)), "PNG")))
    assert out.size == (LONGEST, LONGEST // 2)
    with pytest.raises(ValueError, match="pixels"):
        Pictures().remake(saved(Image.new("1", (10_000, 10_000)), "PNG"))


def test_other_files_and_too_many_pictures_are_refused() -> None:
    for data in (b"", b"<svg/>", b"\x01\0\0\0 EMF", saved(Image.new("RGB", (9, 9)), "PNG")[:40]):
        with pytest.raises(ValueError, match="usable"):
            Pictures().remake(data)
    with pytest.raises(ValueError, match="usable"):
        Pictures().remake(saved(Image.new("RGB", (9, 9)), "WEBP"))
    few = Pictures(most=100)
    data = saved(Image.new("RGB", (9, 9)), "PNG")
    few.remake(data)
    with pytest.raises(ValueError, match="Too many"):
        few.remake(data)


def test_the_hidden_edge_of_a_cropped_picture_is_really_cut_off() -> None:
    image = Image.new("RGB", (100, 50), "red")
    image.paste("blue", (0, 0, 50, 50))
    out = opened(Pictures().remake(saved(image, "PNG"), (0.5, 0, 0, 0)))
    assert (out.size, out.getpixel((0, 0))) == ((50, 50), (255, 0, 0))


def test_clear_and_16_bit_pictures_keep_their_look() -> None:
    clear = opened(Pictures().remake(saved(Image.new("RGBA", (9, 9), (0, 0, 0, 0)), "PNG")))
    assert clear.getpixel((0, 0)) == (0, 0, 0, 0)
    grey = opened(Pictures().remake(saved(Image.new("I;16", (9, 9), 128 * 256), "PNG")))
    assert grey.getpixel((0, 0)) == 128
