"""A job survives a stopped worker and a lost message."""

import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast
from uuid import UUID

import pytest
from sqlalchemy import Engine, text

from conftest import Browser, Post
from core import jobs, queue
from core.database import new_id, transaction
from core.models import Job

pytestmark = pytest.mark.database
API = Path(__file__).parents[1]


def state(id: UUID) -> Job:
    with transaction() as db:
        job = db.get(Job, id)
        assert job
        return job


def make(kind: str, **data: str) -> UUID:
    with transaction() as db:
        id = jobs.start(db, kind, dict(data))
        assert id
        return id


def wait_for(what: Callable[[], bool], seconds: float = 40) -> None:
    end = time.monotonic() + seconds
    while not what():
        assert time.monotonic() < end, "It took too long"
        time.sleep(0.1)


def test_a_failing_job_is_tried_three_times(
    owner: Engine, post: Post, monkeypatch: pytest.MonkeyPatch
) -> None:
    tries: list[int] = []

    def broken(job: Job) -> None:
        tries.append(job.attempts)
        raise ConnectionError("private words")

    monkeypatch.setitem(jobs._handlers, "broken", (broken, "quick"))  # pyright: ignore[reportPrivateUsage]
    id = make("broken")
    for _ in range(5):
        with owner.begin() as c:
            c.execute(text("UPDATE jobs SET not_before = NULL"))
        jobs.run(id)
    assert tries == [1, 2, 3]
    job = state(id)
    assert (job.status, job.error_type) == ("failed", "ConnectionError")
    assert "private" not in (job.error_detail or "")


def test_a_job_that_can_never_work_fails_at_once(
    post: Post, monkeypatch: pytest.MonkeyPatch
) -> None:
    def hopeless(job: Job) -> None:
        raise jobs.CannotFinish("This file is empty.")

    monkeypatch.setitem(jobs._handlers, "hopeless", (hopeless, "quick"))  # pyright: ignore[reportPrivateUsage]
    id = make("hopeless")
    jobs.run(id)
    assert (state(id).status, state(id).error_detail) == ("failed", "This file is empty.")


def test_nothing_is_sent_if_the_save_fails(post: Post) -> None:
    def save_then_fail() -> None:
        with transaction() as db:
            jobs.start(db, "account_email", {"email": "a@example.com", "why": "reset"})
            raise RuntimeError

    with pytest.raises(RuntimeError):
        save_then_fail()
    assert post.waiting == []


def test_the_schedule_needs_its_secret(browser: Browser) -> None:
    client = browser()
    path = "/api/internal/sweep-jobs"
    assert client.post(path).status_code == 404
    assert client.post(path, headers={"x-schedule-secret": "wrong"}).status_code == 404
    secret = {"x-schedule-secret": "a secret for tests only"}
    assert client.post(path, headers=secret).status_code == 200


def worker() -> subprocess.Popen[bytes]:
    command = [sys.executable, "-m", "celery", "-A", "core.slow_worker_for_tests", "worker"]
    return subprocess.Popen([*command, "-P", "solo", "-Q", "slow", "-l", "WARNING"], cwd=API)  # noqa: S603


def test_a_killed_worker_and_a_lost_message(
    owner: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from core import slow_worker_for_tests as slow

    assert slow.HANDLER
    gate, log = tmp_path / "open", tmp_path / "log"
    with owner.begin() as c:
        c.execute(text("DELETE FROM jobs"))  # The sweep below counts any that other tests left.

    # 1. The message to Redis is lost. Nothing happens until the sweep sends it again.
    def lost(id: UUID, queue: str, wait: int = 0, *, last: bool = False) -> None:
        pass

    monkeypatch.setattr(jobs, "send", lost)
    id = make("slow_test", gate=str(gate), log=str(log))
    monkeypatch.undo()
    first = worker()
    try:
        assert jobs.sweep() == 0, "Too new to be called lost"
        with owner.begin() as c:
            c.execute(text("UPDATE jobs SET created_at = created_at - interval '2 minutes'"))
        assert jobs.sweep() == 1
        wait_for(lambda: state(id).status == "running" and log.exists())
    finally:
        # 2. The worker is killed in the middle of the job.
        first.kill()
        first.wait()
    assert state(id).status == "running"
    assert jobs.sweep() == 0, "It may still be alive"

    with owner.begin() as c:
        c.execute(text("UPDATE jobs SET heartbeat_at = now() - interval '3 minutes'"))
    gate.touch()
    second = worker()
    try:
        assert jobs.sweep() == 1
        wait_for(lambda: state(id).status == "succeeded")
    finally:
        second.kill()
        second.wait()
    assert (state(id).attempts, state(id).progress) == (2, 100)
    assert log.read_text() == "started\nstarted\nfinished\n"


def test_old_jobs_cannot_hide_a_lost_one(
    owner: Engine, post: Post, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(jobs._handlers, "late", (lambda _: None, "quick"))  # pyright: ignore[reportPrivateUsage]
    with owner.begin() as c:
        c.execute(text("DELETE FROM jobs"))
        c.execute(
            text(
                "INSERT INTO jobs (id, kind, queue, input, not_before, created_at) "
                "SELECT uuidv7(), 'x', 'quick', '{}', now() - interval '1 hour', "
                "now() - interval '3 hours' "
                "FROM generate_series(1, 700)"
            )
        )
    lost = make("late")
    post.waiting.clear()
    with owner.begin() as c:
        c.execute(
            text("UPDATE jobs SET created_at = now() - interval '2 minutes' WHERE id = :i"),
            {"i": lost},
        )
    assert jobs.sweep() == 701
    assert lost in post.waiting
    assert jobs.sweep() == 0, "They were sent a moment ago"
    with owner.begin() as c:
        c.execute(text("DELETE FROM jobs"))


def test_an_answer_from_a_worker_thought_dead_is_ignored(
    owner: Engine, post: Post, monkeypatch: pytest.MonkeyPatch
) -> None:
    def slow(job: Job) -> None:
        with owner.begin() as c:
            c.execute(
                text("UPDATE jobs SET heartbeat_at = now() - interval '1 hour' WHERE id = :i"),
                {"i": job.id},
            )
        monkeypatch.setitem(jobs._handlers, "late", (lambda _: None, "quick"))  # pyright: ignore[reportPrivateUsage]
        jobs.sweep(only=job.id)
        jobs.run(job.id)
        raise ConnectionError

    monkeypatch.setitem(jobs._handlers, "late", (slow, "quick"))  # pyright: ignore[reportPrivateUsage]
    id = make("late")
    jobs.run(id)
    assert (state(id).status, state(id).attempts) == ("succeeded", 2)


def test_redis_counts_within_a_period() -> None:
    queue._redis().delete("count:test")  # pyright: ignore[reportPrivateUsage]
    assert [queue.count("test", 60) for _ in range(3)] == [1, 2, 3]


def test_the_start_command_alone_decides_how_long_a_job_may_take() -> None:
    # A limit here silently beats the worker's own "--time-limit".
    settings = cast("dict[str, object]", queue.celery().conf)  # pyright: ignore[reportUnknownMemberType]
    assert settings["task_time_limit"] is settings["task_soft_time_limit"] is None


def test_photos_from_the_field_wait_for_everything_else(monkeypatch: pytest.MonkeyPatch) -> None:
    from core import queue

    sent: list[int] = []

    class Fake:
        def send_task(self, name: str, **how: Any) -> None:
            sent.append(how["priority"])

    monkeypatch.setattr(queue, "celery", Fake)
    for last in (True, False):
        queue.send(new_id(), "slow", last=last)
    assert sent == [9, 0]


def test_a_photo_check_stays_last_when_it_is_sent_again(
    owner: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent: list[bool] = []

    def send(id: UUID, queue: str, wait: int = 0, *, last: bool = False) -> None:
        sent.append(last)

    def broken(job: Job) -> None:
        raise RuntimeError("Not today")

    monkeypatch.setattr(jobs, "send", send)
    monkeypatch.setitem(jobs._handlers, "field_check", (broken, "slow"))  # pyright: ignore[reportPrivateUsage]
    with owner.begin() as c:
        c.execute(text("DELETE FROM jobs"))
    id = make("field_check")
    jobs.run(id)
    with owner.begin() as c:
        c.execute(text("UPDATE jobs SET not_before = now() - interval '1 hour'"))
    assert jobs.sweep() == 1
    assert sent == [True] * 3
