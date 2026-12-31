"""Jobs, faults and storage, in numbers."""

from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import Text, func, select
from sqlalchemy.orm import Session

from ai import budget
from core import jobs
from core.models import AuditEvent, ErrorEvent, Job, SignIn, SupportRequest, User
from core.problems import Problem, not_found
from modules.hq import book, markers, purge
from modules.hq.schemas import Engine, FaultShown, JobShown, Summary

STUCK = timedelta(minutes=15)
BACKUP = "backup.made"
DAY, WEEK = timedelta(days=1), timedelta(days=7)
_due = func.greatest(Job.created_at, Job.not_before)
_stuck = (Job.status == "queued", _due < func.now() - STUCK)


def _count(db: Session, *where: object) -> int:
    return db.scalar(select(func.count()).select_from(Job).where(*where)) or 0  # pyright: ignore[reportArgumentType]


def look(db: Session) -> Engine:
    faults = db.execute(
        select(
            func.min(ErrorEvent.source, type_=Text),
            func.min(ErrorEvent.message, type_=Text),
            func.count(),
            func.max(ErrorEvent.created_at),
        )
        .where(ErrorEvent.created_at > func.now() - WEEK)
        .group_by(ErrorEvent.fingerprint)
        .order_by(func.max(ErrorEvent.created_at).desc())
        .limit(50)
    )
    shown = select(Job).where(Job.status.in_(("failed", "queued", "running")))
    return Engine(
        waiting=_count(db, Job.status == "queued"),
        stuck=_count(db, *_stuck),
        running=_count(db, Job.status == "running"),
        failed_today=_count(db, Job.status == "failed", Job.finished_at > func.now() - DAY),
        jobs=[
            JobShown.model_validate(job)
            for job in db.scalars(shown.order_by(Job.created_at.desc()).limit(50))
        ],
        faults=[
            FaultShown(source=source, message=message, times=times, last_at=last)
            for source, message, times, last in faults
        ],
        storage_bytes=db.scalar(select(func.brains_storage_used())) or 0,
        last_backup_at=last_backup(db),
    )


def last_backup(db: Session) -> datetime | None:
    """The nightly backup says so itself, once its file is safely away."""
    made = select(func.max(AuditEvent.created_at)).where(AuditEvent.action == BACKUP)
    return db.scalar(made)


def summary(db: Session) -> Summary:
    def number(query: object) -> int:
        return db.scalar(query) or 0  # pyright: ignore[reportArgumentType, reportCallIssue, reportUnknownVariableType]

    here = (
        select(func.count()).select_from(User).where(User.status == "active", User.kind == "person")
    )
    seen = select(SignIn.user_id).where(SignIn.last_seen_at > func.now() - WEEK)
    today = ErrorEvent.created_at > func.now() - DAY
    return Summary(
        researchers=number(here.where(User.email_verified_at.is_not(None))),
        active_this_week=number(here.where(User.id.in_(seen))),
        faults_today=number(select(func.count()).select_from(ErrorEvent).where(today)),
        stuck_jobs=_count(db, *_stuck),
        open_requests=number(
            select(func.count()).select_from(SupportRequest).where(SupportRequest.status == "open")
        ),
        ai_spent_usd=float(budget.spent(db)),
        ai_near_limit=budget.near_limit(db),
        ai_limit_usd=float(budget.limit(db, "app")),
    )


def try_again(db: Session, person: User, id: UUID) -> None:
    job = db.get(Job, id, with_for_update=True)
    if not job:
        raise not_found()
    if job.status != "failed":
        raise Problem(409, "not_failed", "Only a job that failed can be tried again")
    if not jobs.again(db, job):
        raise Problem(409, "already_waiting", "The same job is already waiting")
    book.write(db, person, "job_again", "failed", "queued", ("job", id))


def cancel(db: Session, person: User, id: UUID) -> None:
    job = db.get(Job, id, with_for_update=True)
    if not job:
        raise not_found()
    if job.kind in (markers.KIND, purge.KIND):
        raise Problem(
            409,
            "must_finish",
            "This job cannot be cancelled",
            "It keeps deleted people deleted and bans in force, also after a restore.",
            "Leave it. It tries again by itself.",
        )
    if job.status not in ("queued", "running"):
        raise Problem(409, "already_finished", "This job has already finished")
    old, job.status, job.finished_at = job.status, "cancelled", func.now()
    db.flush()
    book.write(db, person, "job_cancelled", old, "cancelled", ("job", id))
