"""Tests run on a real Postgres, built from the real migrations, as the app's own role."""

import base64
import os
import re
from collections.abc import Callable, Generator
from dataclasses import dataclass, field
from uuid import UUID

import pytest

SERVER = os.environ.get("BRAINS_TEST_SERVER", "127.0.0.1:55432")
NAME = f"brains_test_{os.getpid()}"
OWNER_URL = f"postgresql+psycopg://brains_owner:local@{SERVER}/{NAME}"
os.environ |= {
    "BRAINS_ENVIRONMENT": "local",
    "BRAINS_WEB_ADDRESS": "http://localhost:3000",
    "BRAINS_DATABASE_URL": f"postgresql+psycopg://brains_app:local@{SERVER}/{NAME}",
    "BRAINS_MIGRATION_URL": OWNER_URL,
    "BRAINS_REDIS_URL": "redis://127.0.0.1:56379/9",
    "BRAINS_ENCRYPTION_KEY": base64.b64encode(bytes(range(32))).decode(),
    "BRAINS_SCHEDULE_SECRET": "a secret for tests only",
    "BRAINS_MAIL_URL": "smtp://127.0.0.1:51025",
    "BRAINS_MAIL_FROM": "BRAINS <no-reply@example.com>",
    "BRAINS_TRUSTED_PROXIES": "0",
}

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Engine, create_engine, text  # noqa: E402

from core import jobs, mail  # noqa: E402
from core.database import engine  # noqa: E402

PASSWORD = "maji-safi-kijijini"  # noqa: S105


@pytest.fixture(scope="session")
def owner() -> Generator[Engine]:
    """A new database, seen as its owner, who ignores row security."""
    from alembic import command
    from alembic.config import Config

    server = create_engine(
        f"postgresql+psycopg://brains_owner:local@{SERVER}/postgres", isolation_level="AUTOCOMMIT"
    )
    with server.connect() as c:
        c.execute(text(f"CREATE DATABASE {NAME}"))
    command.upgrade(Config("alembic.ini"), "head")
    made = create_engine(OWNER_URL)
    yield made
    made.dispose()
    engine().dispose()
    with server.connect() as c:
        c.execute(text(f"DROP DATABASE {NAME} WITH (FORCE)"))
    server.dispose()


@dataclass
class Post:
    """Runs queued jobs at once, and keeps the emails they send."""

    waiting: list[UUID] = field(default_factory=list[UUID])
    sent: list[tuple[str, str, str]] = field(default_factory=list[tuple[str, str, str]])

    def deliver(self) -> None:
        while self.waiting:
            jobs.run(self.waiting.pop(0))

    def link(self, email: str) -> str:
        """The token in the newest email to this address."""
        self.deliver()
        body = next(b for to, _, b in reversed(self.sent) if to == email)
        found = re.search(r"#(\S+)", body)
        assert found, "The email has no link"
        return found.group(1)


@pytest.fixture
def post(owner: Engine, monkeypatch: pytest.MonkeyPatch) -> Post:
    box = Post()

    def send(id: UUID, queue: str, wait: int = 0) -> None:
        box.waiting.append(id)

    def deliver(to: str, subject: str, body: str) -> None:
        box.sent.append((to, subject, body))

    monkeypatch.setattr(jobs, "send", send)
    monkeypatch.setattr(mail, "send", deliver)
    return box


Browser = Callable[[], TestClient]


@pytest.fixture
def browser(post: Post, monkeypatch: pytest.MonkeyPatch) -> Browser:
    from core import routes
    from main import app

    counts: dict[str, int] = {}

    def count(name: str, seconds: int) -> int:
        counts[name] = counts.get(name, 0) + 1
        return counts[name]

    monkeypatch.setattr(routes, "count", count)
    return lambda: TestClient(app, headers={"origin": "http://localhost:3000"})


Researcher = Callable[[str], TestClient]


@pytest.fixture
def researcher(browser: Browser, post: Post) -> Researcher:
    """A browser signed in to a new, confirmed account."""

    def make(email: str) -> TestClient:
        client = browser()
        body = {"full_name": "Amina Mfano", "email": email, "password": PASSWORD}
        assert client.post("/api/v1/auth/sign-up", json=body).status_code == 202
        token = {"token": post.link(email), "password": PASSWORD}
        assert client.post("/api/v1/auth/confirm-email", json=token).status_code == 200
        return client

    return make
