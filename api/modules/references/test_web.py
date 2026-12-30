import http.client
from collections.abc import Mapping

import pytest

from modules.references import web
from modules.references.web import NoAnswer, Reply

URL = "https://api.openalex.org/works?search=water"


@pytest.fixture(autouse=True)
def waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Nobody really waits in these tests."""
    waited: list[float] = []
    monkeypatch.setattr(web.time, "sleep", waited.append)
    return waited


class Script:
    """Gives these replies in turn, and remembers what it was asked."""

    def __init__(self, *replies: Reply | Exception) -> None:
        self.replies, self.asked = list(replies), list[str]()

    def __call__(self, url: str, headers: Mapping[str, str], seconds: float) -> Reply:
        self.asked.append(url)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


@pytest.mark.parametrize(
    "url",
    [
        "http://api.openalex.org/works",
        "https://example.com/works",
        "https://api.openalex.org.example.com/works",
        "https://api.openalex.org:8443/works",
        "https://someone:secret@api.openalex.org/works",
        "https://127.0.0.1/works",
        "file:///etc/passwd",
    ],
)
def test_only_the_suppliers_can_be_reached(url: str) -> None:
    script = Script(Reply(200, b"{}"))
    with pytest.raises(ValueError, match="Not one of the suppliers"):
        web.get(url, ask=script)
    assert script.asked == []


@pytest.mark.parametrize(
    "to",
    [
        "https://example.com/x",
        "http://api.openalex.org/x",
        "http://169.254.169.254/",
        "//evil.test",
    ],
)
def test_a_redirect_to_another_place_is_not_followed(to: str) -> None:
    script = Script(Reply(302, headers={"location": to}))
    with pytest.raises(NoAnswer, match="refused"):
        web.get(URL, ask=script)
    assert script.asked == [URL]


def test_a_redirect_on_the_same_host_is_followed_but_not_forever() -> None:
    script = Script(Reply(301, headers={"location": "/works/W2"}), Reply(200, b"yes"))
    assert web.get(URL, ask=script) == b"yes"
    assert script.asked[1] == "https://api.openalex.org/works/W2"
    circle = Script(*[Reply(301, headers={"location": "/works"})] * 9)
    with pytest.raises(NoAnswer, match="refused"):
        web.get(URL, ask=circle)
    assert len(circle.asked) == 3


def test_one_more_try_and_no_third(waits: list[float]) -> None:
    assert web.get(URL, ask=Script(Reply(503), Reply(200, b"yes"))) == b"yes"
    assert web.get(URL, ask=Script(NoAnswer("down"), Reply(200, b"yes"))) == b"yes"
    assert waits == [1, 1]
    script = Script(Reply(503), Reply(500), Reply(200, b"too late"))
    with pytest.raises(NoAnswer, match="down"):
        web.get(URL, ask=script)
    assert len(script.asked) == 2


def test_it_waits_as_long_as_it_is_told_but_not_for_long(waits: list[float]) -> None:
    script = Script(Reply(429, headers={"retry-after": "2"}), Reply(200, b"yes"))
    assert web.get(URL, ask=script) == b"yes"
    assert waits == [2]
    for wait in ("38", "Wed, 30 Dec 2026 07:28:00 GMT"):
        script = Script(Reply(429, headers={"retry-after": wait}), Reply(200))
        with pytest.raises(NoAnswer, match="busy"):
            web.get(URL, ask=script)
        assert len(script.asked) == 1


@pytest.mark.parametrize(
    ("reply", "reason"),
    [(Reply(403), "refused"), (Reply(400), "refused"), (NoAnswer("slow"), "slow")],
)
def test_no_second_try_when_it_would_not_help(reply: Reply | Exception, reason: str) -> None:
    script = Script(reply)
    with pytest.raises(NoAnswer, match=reason):
        web.get(URL, ask=script)
    assert len(script.asked) == 1


def test_what_is_not_there_is_nothing_and_no_fault() -> None:
    assert web.get(URL, ask=Script(Reply(404, b"no"))) is None


def test_two_questions_to_crossref_have_a_second_between_them(
    waits: list[float], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(web, "_next", {})
    monkeypatch.setattr(web.time, "monotonic", lambda: 100.0)
    url = "https://api.crossref.org/v1/works"
    script = Script(Reply(200), Reply(200))
    web.get(url, ask=script)
    web.get(url, ask=script)
    assert waits == [0, 1]


class Line:
    """Stands in for the connection, so that the limits on the reply itself can be tested."""

    pieces: list[bytes]

    def __init__(self, *_: object, **__: object) -> None: ...
    def request(self, *_: object) -> None: ...
    def close(self) -> None: ...
    def getresponse(self) -> "Line":
        return self

    status = 200

    def getheaders(self) -> list[tuple[str, str]]:
        return [("Content-Type", "application/json")]

    def read1(self, most: int) -> bytes:
        return self.pieces.pop(0) if self.pieces else b""


def test_a_reply_that_is_too_large_is_dropped(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(http.client, "HTTPSConnection", Line)
    monkeypatch.setattr(web, "MOST_BYTES", 5)
    Line.pieces = [b"123", b"45"]
    assert web.ask_once(URL, {}, 5).body == b"12345"
    Line.pieces = [b"123", b"456"]
    with pytest.raises(NoAnswer, match="unreadable"):
        web.ask_once(URL, {}, 5)


def test_a_reply_that_drips_in_is_given_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(http.client, "HTTPSConnection", Line)
    clock = iter(range(0, 100, 2))
    monkeypatch.setattr(web.time, "monotonic", lambda: float(next(clock)))
    Line.pieces = [b"."] * 50
    with pytest.raises(NoAnswer, match="slow"):
        web.ask_once(URL, {}, 5)


@pytest.mark.parametrize(
    ("fault", "reason"),
    [(TimeoutError(), "slow"), (OSError(), "down"), (http.client.BadStatusLine("x"), "down")],
)
def test_a_broken_line_has_a_reason(
    fault: Exception, reason: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: object) -> None:
        raise fault

    monkeypatch.setattr(http.client, "HTTPSConnection", Line)
    monkeypatch.setattr(Line, "request", fail)
    with pytest.raises(NoAnswer, match=reason):
        web.ask_once(URL, {}, 5)
