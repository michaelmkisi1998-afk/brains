"""The clock's program against a small real server, as the host will run it."""

import subprocess
import sys
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

import pytest

from scheduled import TRIES, main

SECRET = "a-long-secret-for-the-clock"  # noqa: S105


class Site:
    def __init__(self) -> None:
        self.answers: dict[str, list[int]] = {}
        self.asked: list[tuple[str, str | None]] = []
        self.address = ""


@pytest.fixture
def site() -> Iterator[Site]:
    seen = Site()

    class Answer(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            seen.asked.append((self.path, self.headers["x-schedule-secret"]))
            waiting = seen.answers.get(self.path, [])
            self.send_response(waiting.pop(0) if waiting else 200)
            self.send_header("content-length", "0")
            self.end_headers()

        def log_message(self, format: str, *args: object) -> None: ...

    server = HTTPServer(("127.0.0.1", 0), Answer)
    Thread(target=server.serve_forever, daemon=True).start()
    seen.address = f"http://127.0.0.1:{server.server_port}"
    yield seen
    server.shutdown()
    server.server_close()


def env(site: Site) -> dict[str, str]:
    return {"BRAINS_API_URL": site.address, "BRAINS_SCHEDULE_SECRET": SECRET}


def test_every_hour_and_every_day(site: Site) -> None:
    assert main("hourly", env(site)) == 0
    assert site.asked == [
        ("/api/internal/sweep-jobs", SECRET),
        ("/api/internal/alert", SECRET),
    ]
    site.asked.clear()
    assert main("daily", env(site)) == 0
    assert site.asked == [("/api/internal/daily", SECRET)]


def test_it_waits_for_a_release_and_then_gives_up(site: Site) -> None:
    waits: list[float] = []
    site.answers["/api/internal/daily"] = [502, 502]
    assert main("daily", env(site), waits.append) == 0
    assert len(waits) == 2
    site.asked.clear()
    site.answers["/api/internal/sweep-jobs"] = [500] * TRIES
    assert main("hourly", env(site), waits.append) == 1
    assert site.asked[-1][0] == "/api/internal/alert", "A failed sweep must not silence the alert"


def test_it_never_follows_a_redirect(site: Site) -> None:
    site.answers["/api/internal/daily"] = [307] * TRIES
    assert main("daily", env(site), lambda _: None) == 1
    assert len(site.asked) == TRIES


def test_the_real_program_shows_no_secret(site: Site) -> None:
    here = Path(__file__).parent
    for words, settings, code in (
        ("daily", env(site), 0),
        ("weekly", env(site), 2),
        ("daily", {}, 2),
    ):
        done = subprocess.run(  # noqa: S603
            [sys.executable, "scheduled.py", words],
            cwd=here,
            env={"SYSTEMROOT": "C:/Windows", **settings},
            capture_output=True,
            text=True,
            check=False,
        )
        assert done.returncode == code, done.stderr
        assert SECRET not in done.stdout + done.stderr
