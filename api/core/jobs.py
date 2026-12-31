"""Slow work. Every job is saved in Postgres first. Redis carries only its ID."""

import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from threading import Event, Thread
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.database import after_commit, new_id, transaction
from core.models import Job
from core.queue import send

log = logging.getLogger(__name__)

BEAT = 15
SILENT = timedelta(seconds=120)
WAITING = timedelta(seconds=60)

Handler = Callable[[Job], None]
_handlers: dict[str, tuple[Handler, Literal["quick", "slow"]]] = {}
LAST = {"field_check"}
"""One study can send thousands of photos in a day, and nobody else's work may wait for them."""


class CannotFinish(Exception):
    """The job will never work, so trying again is pointless. The message is shown to people."""


def handles(kind: str, queue: Literal["quick", "slow"] = "quick") -> Callable[[Handler], Handler]:
    """The handler must be safe to run twice."""

    def register(handler: Handler) -> Handler:
        _handlers[kind] = (handler, queue)
        return handler

    return register


def start(
    db: Session,
    kind: str,
    data: dict[str, Any],
    *,
    user: UUID | None = None,
    project: UUID | None = None,
    dedupe: str | None = None,
    after: timedelta | None = None,
) -> UUID | None:
    """Save a job and send it once the transaction commits. None if the same one is waiting.

    With `after`, the hourly sweep sends it once that much time has passed.
    """
    queue = _handlers[kind][1]
    id = new_id()
    row: dict[str, Any] = {
        "id": id,
        "kind": kind,
        "queue": queue,
        "input": data,
        "dedupe_key": dedupe,
    }
    row |= {"user_id": user, "project_id": project}
    if after:
        row["not_before"] = datetime.now(UTC) + after
    made = db.scalar(insert(Job).values(row).on_conflict_do_nothing().returning(Job.id))
    # An email is sent even if the same one is waiting. Otherwise a quicker answer would show
    # that it is, and so that an address has an account. The worker ignores an unknown ID.
    if not after and (made or not project):
        after_commit(db, lambda: send(id, queue, last=kind in LAST))
    return made


def newest(db: Session, dedupe: str) -> Job | None:
    """The last job of this name, so that a screen can say how it goes or why it failed. Ask this
    before reading what the job writes: if it ends in between, the screen looks once more. The other
    way round, old facts would be shown as the last word. Nothing
    for the owner who only looks: jobs belong to no project, so they are closed to that look."""
    if db.info.get("look_only"):
        return None
    look(db, dedupe)
    query = select(Job).where(Job.dedupe_key == dedupe).order_by(Job.created_at.desc(), Job.id)
    return db.scalar(query.limit(1))


def again(db: Session, job: Job) -> bool:
    """Start a job that failed from the beginning. False if the same one is already waiting."""
    fresh = {"status": "queued", "attempts": 0, "finished_at": None, "not_before": None}
    fresh |= {"heartbeat_at": None, "error_type": None, "error_detail": None}
    try:
        with db.begin_nested():
            db.execute(update(Job).where(Job.id == job.id).values(fresh))
    except IntegrityError:
        return False
    id, queue, last = job.id, job.queue, job.kind in LAST
    after_commit(db, lambda: send(id, queue, last=last))
    return True


def look(db: Session, dedupe: str) -> bool:
    """Someone is checking progress, so a lost job is sent again now, not at the hourly sweep.

    Once a minute at most, however often they ask. False if no such job is waiting or running.
    """
    if db.info.get("look_only"):
        return True  # Only the researcher's own look may change what they see.
    active = (Job.dedupe_key == dedupe, Job.status.in_(("queued", "running")))
    id = db.scalar(select(Job.id).where(*active))
    if id:
        after_commit(db, lambda: _sweep_one(id))
    return id is not None


def _sweep_one(id: UUID) -> None:
    sweep(only=id)


def run(job_id: UUID) -> None:
    """Called by the worker. Only one worker can take a job."""
    with transaction() as db:
        job = db.scalar(
            update(Job)
            .where(Job.id == job_id, Job.status == "queued")
            .where(or_(Job.not_before.is_(None), Job.not_before <= func.now()))
            .values(
                status="running",
                attempts=Job.attempts + 1,
                started_at=func.now(),
                heartbeat_at=func.now(),
            )
            .returning(Job)
        )
    if not job:
        return
    done = Event()
    pulse = Thread(target=_beat, args=(job.id, job.attempts, done), daemon=True)
    pulse.start()
    try:
        _handlers[job.kind][0](job)
    except CannotFinish as error:
        _finish(job, "failed", type(error).__name__, str(error))
    except Exception as error:
        log.exception("Job %s failed on try %s", job.id, job.attempts)
        if job.attempts >= job.max_attempts:
            _finish(job, "failed", type(error).__name__, "It failed several times.")
        else:
            _again(job, type(error).__name__)
    else:
        _finish(job, "succeeded")
    finally:
        done.set()


def _mine(job: Job) -> Any:
    # If this worker was thought dead and the job was given away, its answer no longer counts.
    return (Job.id == job.id, Job.status == "running", Job.attempts == job.attempts)


def _finish(job: Job, status: str, error: str | None = None, detail: str | None = None) -> None:
    values: dict[str, Any] = {"status": status, "finished_at": func.now()}
    values |= {"error_type": error, "error_detail": detail}
    if status == "succeeded":
        values["progress"] = 100
        if not job.project_id:
            values["input"] = {}  # It may hold an address, which is not needed any more.
    with transaction() as db:
        db.execute(update(Job).where(*_mine(job)).values(values))


def _again(job: Job, error: str) -> None:
    wait = 10 * 4 ** (job.attempts - 1)  # 10 seconds, then 40.
    later = datetime.now(UTC) + timedelta(seconds=wait)
    with transaction() as db:
        db.execute(
            update(Job)
            .where(*_mine(job))
            .values(status="queued", not_before=later, error_type=error)
        )
        after_commit(db, lambda: send(job.id, job.queue, wait + 1, last=job.kind in LAST))


def _beat(job_id: UUID, attempt: int, done: Event) -> None:
    while not done.wait(BEAT):
        try:
            with transaction() as db:
                db.execute(
                    update(Job)
                    .where(Job.id == job_id, Job.status == "running", Job.attempts == attempt)
                    .values(heartbeat_at=func.now())
                )
        except Exception:
            log.exception("Could not record that job %s is alive", job_id)


def sweep(only: UUID | None = None) -> int:
    """Give back jobs whose worker died, and send again any that Redis lost. Safe to repeat."""
    now = datetime.now(UTC)
    with transaction() as db:
        dead = (Job.status == "running", Job.heartbeat_at < now - SILENT)
        mine = () if only is None else (Job.id == only,)
        db.execute(
            update(Job)
            .where(*dead, *mine, Job.attempts >= Job.max_attempts)
            .values(
                status="failed",
                finished_at=func.now(),
                error_type="WorkerStopped",
                error_detail="It stopped several times.",
            )
        )
        db.execute(update(Job).where(*dead, *mine).values(status="queued", not_before=None))
        waiting = db.execute(
            update(Job)
            .where(Job.status == "queued", *mine)
            .where(func.coalesce(Job.not_before, Job.created_at) < now - WAITING)
            .values(not_before=func.now())
            .returning(Job.id, Job.queue, Job.kind)
        ).all()
    for job_id, queue, kind in waiting:
        send(job_id, queue, last=kind in LAST)
    return len(waiting)
