"""The only way out to the suppliers: fixed hosts, https, no other redirects, and limits on time and
size."""

import http.client
import ssl
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from functools import lru_cache
from threading import Lock
from typing import Literal
from urllib.parse import urljoin, urlsplit

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from core.settings import ENV_FILE

MOST_SECONDS = 25.0
"""For one supplier, with its second try. Crossref took from 1 to 25 on 29 December 2026."""
MOST_BYTES = 5_000_000
LONGEST_WAIT = 3.0
"""If a supplier asks for more patience than this, it is missing from the answer instead."""
GAPS = {"api.openalex.org": 0.0, "api.crossref.org": 1.0, "api.semanticscholar.org": 1.0}
"""The allowed hosts, and the seconds that each wants between two questions. Crossref and Semantic
Scholar also want only one at a time."""

Reason = Literal["down", "slow", "busy", "refused", "unreadable"]


class NoAnswer(Exception):
    def __init__(self, reason: Reason) -> None:
        super().__init__(reason)
        self.reason: Reason = reason


class ScholarSettings(BaseSettings):
    """All may stay empty. Then BRAINS asks as an unnamed visitor, whom suppliers serve last."""

    model_config = SettingsConfigDict(env_prefix="BRAINS_", env_file=ENV_FILE, extra="ignore")

    openalex_key: SecretStr = SecretStr("")
    semantic_scholar_key: SecretStr = SecretStr("")
    crossref_contact: SecretStr = SecretStr("")
    """An address of BRAINS itself for Crossref to write to. Never a researcher's."""


@lru_cache
def settings() -> ScholarSettings:
    return ScholarSettings()


@dataclass(frozen=True)
class Reply:
    status: int
    body: bytes = b""
    headers: Mapping[str, str] = field(default_factory=dict[str, str])
    """With small letters in their names."""


Ask = Callable[[str, Mapping[str, str], float], Reply]
"""Takes an address, headers and the seconds it may last. Tests give their own."""
_turns = {host: Lock() for host in GAPS}
_next: dict[str, float] = {}


def _allowed(url: str) -> bool:
    try:
        parts = urlsplit(url)
        return (
            parts.scheme == "https"
            and parts.hostname in GAPS
            and parts.netloc == parts.hostname  # So no other port, and no name or password.
        )
    except ValueError:
        return False


def ask_once(url: str, headers: Mapping[str, str], seconds: float) -> Reply:
    parts = urlsplit(url)
    until = time.monotonic() + seconds
    secure = ssl.create_default_context()
    line = http.client.HTTPSConnection(parts.netloc, timeout=max(seconds, 0.1), context=secure)
    try:
        line.request(
            "GET", f"{parts.path}?{parts.query}" if parts.query else parts.path, None, {**headers}
        )
        got = line.getresponse()
        body = b""
        while piece := got.read1(65_536):
            body += piece
            if len(body) > MOST_BYTES:
                raise NoAnswer("unreadable")
            if time.monotonic() > until:
                raise NoAnswer("slow")
        return Reply(got.status, body, {k.lower(): v for k, v in got.getheaders()})
    except TimeoutError as e:
        raise NoAnswer("slow") from e
    except (OSError, http.client.HTTPException) as e:
        raise NoAnswer("down") from e
    finally:
        line.close()


def _follow(url: str, headers: Mapping[str, str], until: float, ask: Ask) -> Reply:
    for _ in range(3):
        reply = ask(url, headers, until - time.monotonic())
        if reply.status not in (301, 302, 303, 307, 308):
            return reply
        there = urljoin(url, reply.headers.get("location", ""))
        if not _allowed(there) or urlsplit(there).hostname != urlsplit(url).hostname:
            break
        url = there
    raise NoAnswer("refused")


def _wait_of(reply: Reply) -> float:
    try:
        return max(float(reply.headers.get("retry-after", "1")), 0)
    except ValueError:  # It may also be a date.
        return LONGEST_WAIT + 1


def get(url: str, headers: Mapping[str, str] | None = None, ask: Ask = ask_once) -> bytes | None:
    """The reply, or nothing if the supplier says that it does not have it."""
    if not _allowed(url):
        raise ValueError("Not one of the suppliers")
    host = urlsplit(url).hostname or ""
    headers = {"Accept": "application/json", "User-Agent": "reference-check/1.0", **(headers or {})}
    until = time.monotonic() + MOST_SECONDS
    if not GAPS[host]:
        return _twice(url, headers, until, ask)
    if not _turns[host].acquire(timeout=MOST_SECONDS):
        raise NoAnswer("busy")
    try:
        time.sleep(max(_next.get(host, 0) - time.monotonic(), 0))
        return _twice(url, headers, until, ask)
    finally:
        _next[host] = time.monotonic() + GAPS[host]
        _turns[host].release()


def _twice(url: str, headers: Mapping[str, str], until: float, ask: Ask) -> bytes | None:
    """One more try, but not if it was slow: that would only burden it more."""
    for last in (False, True):
        wait, problem = 1.0, NoAnswer("down")
        try:
            reply = _follow(url, headers, until, ask)
        except NoAnswer as e:
            if e.reason != "down":
                raise
            problem = e
        else:
            if reply.status == 200:
                return reply.body
            if reply.status in (404, 410):
                return None
            if reply.status == 429:
                wait, problem = _wait_of(reply), NoAnswer("busy")
            elif reply.status < 500:
                raise NoAnswer("refused")
        if last or wait > LONGEST_WAIT or time.monotonic() + wait >= until:
            raise problem
        time.sleep(wait)
    raise AssertionError  # The loop always ends above.
