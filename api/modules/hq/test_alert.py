import smtplib
from collections.abc import Callable, Iterator

import pytest
from sqlalchemy import Engine, text

from conftest import Boss, Browser, Post
from core import mail
from core.database import transaction
from core.settings import settings
from modules.hq import alert

pytestmark = pytest.mark.database
SECRET = {"x-schedule-secret": "a secret for tests only"}
ALERT, MADE = "/api/internal/alert", "/api/internal/backup-made"
FAULT = (
    "INSERT INTO error_events (id, source, error_type, message, fingerprint, created_at) "
    "VALUES (uuidv7(), 'api', 'KeyError', :m, :f, now() - make_interval(hours => :h))"
)
JOB = (
    "INSERT INTO jobs (id, kind, queue, status, error_type, error_detail, created_at, finished_at) "
    "VALUES (uuidv7(), :k, 'slow', :s, :e, 'secret words', now() - make_interval(mins => :m), "
    "CASE WHEN :s = 'failed' THEN now() END)"
)


@pytest.fixture
def counts(monkeypatch: pytest.MonkeyPatch, owner: Engine) -> Iterator[dict[str, int]]:
    kept: dict[str, int] = {}

    def count(name: str, seconds: int) -> int:
        assert seconds == 86400
        kept[name] = kept.get(name, 0) + 1
        return kept[name]

    def forget(name: str) -> None:
        kept.pop(name, None)

    monkeypatch.setattr(alert, "count", count)
    monkeypatch.setattr(alert, "forget", forget)
    with owner.begin() as c:
        c.execute(text("DELETE FROM jobs"))
        c.execute(text("DELETE FROM error_events"))
    yield kept
    with owner.begin() as c:  # HQ shows the last backup, and other tests look at that.
        c.execute(text("DELETE FROM audit_events WHERE action = 'backup.made'"))


@pytest.fixture
def run(owner: Engine) -> Callable[..., None]:
    def once(sql: str, **values: object) -> None:
        with owner.begin() as c:
            c.execute(text(sql), values)

    return once


def test_the_owner_is_told_once(
    boss: Boss, browser: Browser, post: Post, counts: dict[str, int], run: Callable[..., None]
) -> None:
    clock = browser()
    post.sent.clear()
    assert clock.post(ALERT, headers=SECRET).json()["message"] == "0 new problems"
    assert post.sent == [], "All is well, so there is no email"

    run(FAULT, m="KeyError in _check:210", f="one", h=0)
    run(FAULT, m="KeyError in _check:210", f="one", h=1)
    run(FAULT, m="KeyError in long_ago:1", f="old", h=25)
    run(JOB, k="document_read", s="failed", e="SandboxError", m=5)
    run(JOB, k="file_check", s="failed", e="CannotFinish", m=5)
    run(JOB, k="account_email", s="queued", e=None, m=16)
    run(JOB, k="account_email", s="queued", e=None, m=14)
    assert clock.post(ALERT, headers=SECRET).json()["message"] == "3 new problems"
    ((to, subject, body),) = post.sent
    assert to == boss.client.get("/api/v1/me").json()["email"]
    assert subject == "BRAINS needs you: 3 new problems"
    assert "- Fault, 2 times: KeyError in _check:210\n" in body
    assert "- 1 job of the kind document_read failed every try: SandboxError\n" in body
    assert "- 1 job has waited more than 15 minutes." in body
    assert "http://localhost:3000/admin/engine" in body
    assert "long_ago" not in body
    assert "CannotFinish" not in body
    assert "secret words" not in body

    assert clock.post(ALERT, headers=SECRET).json()["message"] == "0 new problems"
    run(FAULT, m="KeyError in _other:7", f="two", h=0)
    assert clock.post(ALERT, headers=SECRET).json()["message"] == "1 new problems"
    assert len(post.sent) == 2
    assert "_check" not in post.sent[1][2]


@pytest.mark.usefixtures("boss")
def test_an_email_that_fails_is_tried_again(
    browser: Browser,
    post: Post,
    counts: dict[str, int],
    run: Callable[..., None],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run(FAULT, m="KeyError in x:1", f="three", h=0)

    def broken(*_: str) -> None:
        raise smtplib.SMTPServerDisconnected

    works = mail.send
    monkeypatch.setattr(mail, "send", broken)
    with pytest.raises(smtplib.SMTPServerDisconnected):
        browser().post(ALERT, headers=SECRET)
    assert counts == {}
    monkeypatch.setattr(mail, "send", works)
    post.sent.clear()
    assert browser().post(ALERT, headers=SECRET).json()["message"] == "2 new problems"
    ((_, _, body),) = post.sent
    assert "KeyError in x:1" in body
    assert "SMTPServerDisconnected in" in body, "The failed email is a fault of its own"


@pytest.mark.usefixtures("boss", "counts")
def test_a_stopped_queue_does_not_stop_the_alert(
    browser: Browser, post: Post, run: Callable[..., None], monkeypatch: pytest.MonkeyPatch
) -> None:
    def gone(name: str, seconds: int) -> int:
        raise ConnectionError

    monkeypatch.setattr(alert, "count", gone)
    run(FAULT, m="KeyError in x:1", f="four", h=0)
    post.sent.clear()
    assert browser().post(ALERT, headers=SECRET).status_code == 200
    assert len(post.sent) == 1


@pytest.mark.usefixtures("counts")
def test_a_missing_backup_is_noticed(
    boss: Boss,
    owner: Engine,
    browser: Browser,
    post: Post,
    run: Callable[..., None],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = browser()
    post.sent.clear()
    assert clock.post(ALERT, headers=SECRET).json()["message"] == "0 new problems"
    monkeypatch.setattr(settings(), "environment", "production")
    assert clock.post(ALERT, headers=SECRET).json()["message"] == "1 new problems"
    assert "No backup was made in the last 26 hours." in post.sent[0][2]
    monkeypatch.setattr(settings(), "environment", "local")

    made = {"name": "db/2026-12-30T003000Z.dump.age", "bytes": 162389, "sha256": "0a" * 32}
    assert clock.post(MADE, json=made).status_code == 404, "Only the schedule may say so"
    for wrong in ({}, made | {"sha256": "short"}, made | {"name": "db/newest"}):
        assert clock.post(MADE, json=wrong, headers=SECRET).status_code == 422
    assert clock.post(MADE, json=made, headers=SECRET).status_code == 200
    with owner.connect() as c:
        kept = c.execute(text("SELECT details FROM audit_events WHERE action = 'backup.made'"))
        assert kept.scalar_one() == made
    assert boss.client.get("/api/v1/hq/engine").json()["last_backup_at"]
    monkeypatch.setattr(settings(), "environment", "production")
    with transaction() as db:
        assert alert.troubles(db) == []
    run(
        "UPDATE audit_events SET created_at = now() - interval '27 hours' "
        "WHERE action = 'backup.made'"
    )
    with transaction() as db:
        assert [found.key for found in alert.troubles(db)] == ["backup"]


@pytest.mark.parametrize("way", ["/api/v1/..%2finternal/alert", "/api/v1/..%5cinternal/alert"])
def test_no_hidden_way_leads_to_the_clocks_addresses(browser: Browser, way: str) -> None:
    """The site passes these on as they are, even with the right secret."""
    assert browser().post(way, headers=SECRET).status_code == 404
