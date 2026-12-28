import base64
import json
import traceback
from typing import get_args

import pytest

from core.sandbox import SandboxError
from modules.documents import importer
from modules.documents.importer import SENTENCES, CannotRead, read
from sandbox import draft

SECRET = "Respondent Asha said"  # noqa: S105


def answer(monkeypatch: pytest.MonkeyPatch, raw: bytes) -> None:
    def run(*_: object) -> bytes:
        return raw

    monkeypatch.setattr(importer, "read_file", run)


def content(text: str = SECRET, picture: bytes | None = None, **more: object) -> dict[str, object]:
    block: dict[str, object] = {"kind": "paragraph", "runs": [{"text": text}]}
    if picture is not None:
        image = base64.b64encode(picture).decode()
        block = {"kind": "figure", "image": image, "width_cm": 5}
    return {"content": {"sections": [{"part": "body", "blocks": [block]}]} | more}


def test_a_good_answer_is_the_content(monkeypatch: pytest.MonkeyPatch) -> None:
    answer(monkeypatch, json.dumps(content(pages=3, lost={"comment": 2})).encode())
    found = read(b"", "docx")
    assert (found.pages, found.lost, len(found.sections)) == (3, {"comment": 2}, 1)
    answer(monkeypatch, json.dumps(content(r"C:\books \\u0000 typed")).encode())
    assert read(b"", "docx")


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        SECRET.encode(),
        json.dumps(content() | {"note": SECRET}).encode(),
        json.dumps(content(lost={SECRET: 1})).encode(),
        json.dumps(content(pages=SECRET)).encode(),
        json.dumps(content(SECRET + "\x00")).encode(),
        json.dumps(content(SECRET + "\x0c")).encode(),
        json.dumps(content(picture=b"<svg onload=x>")).encode(),
        json.dumps(content()).encode() + b"{}",
        json.dumps({"cannot": SECRET}).encode(),
        json.dumps({"cannot": "broken", "file": SECRET}).encode(),
        json.dumps({"cannot": "broken", "line": SECRET}).encode(),
    ],
)
def test_any_other_answer_is_a_fault_that_quotes_nothing(
    monkeypatch: pytest.MonkeyPatch, raw: bytes
) -> None:
    answer(monkeypatch, raw)
    with pytest.raises(SandboxError, match="unknown answer") as caught:
        read(b"", "docx")
    error: BaseException | None = caught.value
    while error:  # Also the errors behind it, which an error report would show.
        assert SECRET not in "".join(traceback.format_exception_only(error))
        error = error.__context__


def test_a_file_that_can_never_be_read_says_why(monkeypatch: pytest.MonkeyPatch) -> None:
    answer(monkeypatch, b'{"cannot": "too_many_pages", "file": "read_pdf", "line": 12}')
    with pytest.raises(CannotRead, match="more than 200 pages") as caught:
        read(b"", "pdf")
    assert (caught.value.reason, caught.value.where) == ("too_many_pages", "read_pdf:12")
    assert not isinstance(caught.value, SandboxError)


def test_both_sides_know_the_same_reasons() -> None:
    assert set(get_args(draft.Cannot)) == set(get_args(importer.Reason)) == set(SENTENCES)
    assert f"more than {draft.MOST_PAGES} pages" in SENTENCES["too_many_pages"]
