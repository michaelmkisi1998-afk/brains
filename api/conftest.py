"""Tests run on a real Postgres, built from the real migrations, as the app's own role."""

import base64
import os
import re
from collections.abc import Callable, Generator, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID

import pytest

HERE = "postgresql+psycopg://{}:local@127.0.0.1:55432"
# Set both to test on another server, such as a Neon branch, with the app's one pooled.
OWNER_SERVER = os.environ.get("BRAINS_TEST_OWNER_SERVER", HERE.format("brains_owner"))
APP_SERVER = os.environ.get("BRAINS_TEST_APP_SERVER", HERE.format("brains_app"))
NAME = f"brains_test_{os.getpid()}"
OWNER_URL = f"{OWNER_SERVER}/{NAME}"
os.environ |= {
    "BRAINS_ENVIRONMENT": "local",
    "BRAINS_WEB_ADDRESS": "http://localhost:3000",
    "BRAINS_DATABASE_URL": f"{APP_SERVER}/{NAME}",
    "BRAINS_MIGRATION_URL": OWNER_URL,
    "BRAINS_PRIVACY_URL": f"{APP_SERVER.replace('brains_app', 'brains_privacy')}/{NAME}",
    "BRAINS_VIEW_URL": f"{APP_SERVER.replace('brains_app', 'brains_viewer')}/{NAME}",
    "BRAINS_REDIS_URL": "redis://127.0.0.1:56379/9",
    "BRAINS_ENCRYPTION_KEY": base64.b64encode(bytes(range(32))).decode(),
    "BRAINS_SCHEDULE_SECRET": "a secret for tests only",
    "BRAINS_MAIL_URL": "smtp://127.0.0.1:51025",
    "BRAINS_MAIL_FROM": "BRAINS <no-reply@example.com>",
    "BRAINS_ADDRESS_HEADER": "none",
    "BRAINS_FILES_URL": "http://127.0.0.1:57070",
    "BRAINS_FILES_PUBLIC_URL": "",
    "BRAINS_FILES_BUCKET": NAME.replace("_", "-"),
    "BRAINS_FILES_KEY": "local",
    "BRAINS_FILES_SECRET": "localsecret",
    "BRAINS_AI_KEY": "",  # So that no test can reach Claude, even by mistake.
}

from fastapi.testclient import TestClient  # noqa: E402
from httpx2 import Response  # noqa: E402
from pyotp.totp import TOTP  # noqa: E402
from sqlalchemy import Engine, create_engine, text  # noqa: E402

from core import accounts, jobs, login_records, mail, store  # noqa: E402
from core.database import engine  # noqa: E402
from core.owner import mark_owner  # noqa: E402
from modules.rule_pack import loader  # noqa: E402

PASSWORD = "maji-safi-kijijini"  # noqa: S105


@pytest.fixture(scope="session")
def owner() -> Generator[Engine]:
    """A new database, seen as its owner, who ignores row security."""
    from alembic import command
    from alembic.config import Config

    server = create_engine(f"{OWNER_SERVER}/postgres", isolation_level="AUTOCOMMIT")
    with server.connect() as c:
        c.execute(text(f"CREATE DATABASE {NAME}"))
    command.upgrade(Config("alembic.ini"), "head")
    loader.load(OWNER_URL)
    made = create_engine(OWNER_URL)
    yield made
    made.dispose()
    engine().dispose()
    with server.connect() as c:
        c.execute(text(f"DROP DATABASE {NAME} WITH (FORCE)"))
    server.dispose()


@pytest.fixture(scope="session")
def _bucket() -> Generator[None]:  # pyright: ignore[reportUnusedFunction]
    store.make_bucket()
    yield
    store.empty_test_bucket()
    store.remove_test_bucket()


@pytest.fixture
def bucket(_bucket: None, owner: Engine) -> None:
    """An empty bucket and no waiting jobs, whatever ran before and in whatever order."""
    store.empty_test_bucket()
    with owner.begin() as c:
        c.execute(text("DELETE FROM jobs"))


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

    def send(id: UUID, queue: str, wait: int = 0, *, last: bool = False) -> None:
        box.waiting.append(id)

    def deliver(to: str, subject: str, body: str) -> None:
        box.sent.append((to, subject, body))

    counts: dict[str, int] = {}

    def count(name: str, seconds: int) -> int:
        counts[name] = counts.get(name, 0) + 1
        return counts[name]

    monkeypatch.setattr(accounts, "count", count)
    monkeypatch.setattr(jobs, "send", send)
    monkeypatch.setattr(mail, "send", deliver)
    return box


Browser = Callable[..., TestClient]
"""Takes the internet address the person is at, if it matters."""


@pytest.fixture
def browser(post: Post, monkeypatch: pytest.MonkeyPatch) -> Browser:
    from core import routes
    from main import app

    counts: dict[str, int] = {}

    def count(name: str, seconds: int) -> int:
        counts[name] = counts.get(name, 0) + 1
        return counts[name]

    monkeypatch.setattr(routes, "count", count)
    # A slow computer must not outlast the first wait in the middle of a test.
    monkeypatch.setattr(login_records, "FIRST_WAIT", 60)

    def make(address: str = "testclient") -> TestClient:
        origin = {"origin": "http://localhost:3000"}
        return TestClient(app, headers=origin, client=(address, 50000))

    return make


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


class Boss:
    """The owner or an admin. Gives a new code each time, as the phone does every 30 seconds."""

    def __init__(self, client: TestClient, owner: Engine) -> None:
        self.client, self.database = client, owner
        self.id = client.get("/api/v1/me").json()["id"]
        secret = client.post("/api/v1/auth/two-step/start", json={"password": PASSWORD}).json()[
            "secret"
        ]
        self.phone = TOTP(secret)
        code = {"code": self.phone.now()}
        assert client.post("/api/v1/auth/two-step/turn-on", json=code).status_code == 200

    def code(self) -> str:
        with self.database.begin() as c:
            c.execute(text("UPDATE users SET totp_last_step = 0 WHERE id = :i"), {"i": self.id})
        return self.phone.now()

    def do(self, person: str, action: str, **body: object) -> Response:
        needs_code = action in ("ban", "remove", "admin")
        body |= {"code": self.code()} if needs_code else {}
        kept = {"json": body} if body else {}
        return self.client.post(f"/api/v1/hq/people/{person}/{action}", **kept)  # pyright: ignore[reportArgumentType]


@pytest.fixture
def boss(owner: Engine, researcher: Researcher) -> Iterator[Boss]:
    with owner.begin() as c:
        c.execute(text("UPDATE users SET is_owner = false, is_admin = false"))
        c.execute(text("DELETE FROM login_events"))
    email = f"boss-{datetime.now(UTC).timestamp()}@example.com"
    made = Boss(researcher(email), owner)
    mark_owner(OWNER_URL, email)
    yield made
    with owner.begin() as c:
        c.execute(text("UPDATE users SET is_owner = false, is_admin = false"))
