"""How an email leaves. Nothing here reaches a real supplier."""

import http.client
import json
from typing import Any

import pytest
from pydantic import SecretStr

from core import mail
from core.settings import settings

KEY = "re_a_key_for_tests"


class Line:
    asked: list[Any]
    status = 200

    def __init__(self, host: str, timeout: float) -> None:
        self.asked.append(host)

    def request(self, method: str, path: str, body: str, headers: dict[str, str]) -> None:
        self.asked.append((method, path, json.loads(body), headers))

    def getresponse(self) -> "Line":
        return self

    def close(self) -> None:
        self.asked.append("closed")


@pytest.fixture
def line(monkeypatch: pytest.MonkeyPatch) -> type[Line]:
    class Mine(Line):
        asked: list[Any] = []  # noqa: RUF012

    address = SecretStr(f"https://resend:{KEY}@api.resend.com/emails")
    changed = settings().model_copy(update={"mail_url": address})
    monkeypatch.setattr(mail, "settings", lambda: changed)
    monkeypatch.setattr(http.client, "HTTPSConnection", Mine)
    return Mine


def test_resend_gets_the_email_with_the_key_in_a_header(line: type[Line]) -> None:
    mail.send("amina@example.com", "Habari", "Line one\n\nLine two")
    host, (method, path, body, headers), end = line.asked
    assert (host, method, path, end) == ("api.resend.com", "POST", "/emails", "closed")
    assert body == {
        "from": settings().mail_from,
        "to": ["amina@example.com"],
        "subject": "Habari",
        "text": "Line one\n\nLine two",
    }
    assert headers["Authorization"] == f"Bearer {KEY}"


@pytest.mark.parametrize("status", [302, 403, 429, 500])
def test_a_refusal_is_a_fault_that_tells_no_secret(line: type[Line], status: int) -> None:
    line.status = status
    with pytest.raises(mail.NotSent) as said:
        mail.send("amina@example.com", "Habari", "A link")
    assert str(said.value) == f"Resend answered {status}"
    assert line.asked[-1] == "closed"


@pytest.mark.parametrize("url", ["smtps://u:p@mail.test", "smtp://u:p@mail.test", "mail.test"])
def test_a_login_is_never_dropped_without_a_word(monkeypatch: pytest.MonkeyPatch, url: str) -> None:
    changed = settings().model_copy(update={"mail_url": SecretStr(url)})
    monkeypatch.setattr(mail, "settings", lambda: changed)
    with pytest.raises(mail.NotSent, match="must be"):
        mail.send("amina@example.com", "Habari", "A link")


def test_the_key_goes_to_no_other_host(line: type[Line], monkeypatch: pytest.MonkeyPatch) -> None:
    other = SecretStr(f"https://resend:{KEY}@api.resend.com.elsewhere.test/emails")
    changed = settings().model_copy(update={"mail_url": other})
    monkeypatch.setattr(mail, "settings", lambda: changed)
    with pytest.raises(mail.NotSent, match="another host"):
        mail.send("amina@example.com", "Habari", "A link")
    assert line.asked == []
