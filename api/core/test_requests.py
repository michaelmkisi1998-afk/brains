"""The visitor's address, as it reaches the API behind the host and behind the website."""

import pytest
from starlette.requests import Request

from core.requests import client_address
from core.settings import settings

WEBSITE = "10.0.0.7"


def seen(monkeypatch: pytest.MonkeyPatch, header: str, *sent: tuple[str, str]) -> str | None:
    monkeypatch.setattr(settings(), "address_header", header)
    headers = [(name.encode(), value.encode()) for name, value in sent]
    scope = {"type": "http", "headers": headers, "client": (WEBSITE, 50000)}
    return client_address(Request(scope))


def test_a_forged_forwarded_for_changes_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    real = ("x-real-ip", "196.41.60.5")
    for forged in ("1.2.3.4", "1.2.3.4, 5.6.7.8", "196.41.60.99", "", "rubbish"):
        sent = (("x-forwarded-for", forged), real, ("forwarded", f"for={forged}"))
        assert seen(monkeypatch, "x-real-ip", *sent) == "196.41.60.5"


def test_two_people_have_two_addresses(monkeypatch: pytest.MonkeyPatch) -> None:
    first = seen(monkeypatch, "x-real-ip", ("x-real-ip", "196.41.60.5"))
    second = seen(monkeypatch, "x-real-ip", ("x-real-ip", "2c0f:fb50::1"))
    assert (first, second) == ("196.41.60.5", "2c0f:fb50:0000:0000:0000:0000:0000:0001")


@pytest.mark.parametrize(
    "sent",
    [
        [],
        [("x-real-ip", "1.2.3.4"), ("x-real-ip", "196.41.60.5")],
        [("x-real-ip", "1.2.3.4, 196.41.60.5")],
        [("x-real-ip", "not an address")],
        [("x-real-ip", "")],
    ],
)
def test_a_doubtful_header_is_not_believed(
    monkeypatch: pytest.MonkeyPatch, sent: list[tuple[str, str]]
) -> None:
    """Then the address is that of our own website, which a visitor cannot choose."""
    assert seen(monkeypatch, "x-real-ip", *sent) == WEBSITE


def test_on_this_pc_no_header_is_believed(monkeypatch: pytest.MonkeyPatch) -> None:
    sent = (("x-real-ip", "1.2.3.4"), ("x-forwarded-for", "1.2.3.4"))
    assert seen(monkeypatch, "none", *sent) == WEBSITE
