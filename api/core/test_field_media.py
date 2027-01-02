"""What a phone recorded, checked in the real sandbox with the real virus scanner."""

import pytest

from core import files_for_tests as made
from core.sandbox import MediaType, check_file

pytestmark = [pytest.mark.sandbox, pytest.mark.xdist_group("virus-scan")]
JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00"


def test_a_photo_is_clean() -> None:
    assert check_file(JPEG + b"\0" * 500, "jpeg") is None


@pytest.mark.parametrize("type", ["jpeg", "m4a"])
def test_another_file_is_no_photo_and_no_sound(type: MediaType) -> None:
    assert check_file(made.pdf(), type) == "wrong_type"
