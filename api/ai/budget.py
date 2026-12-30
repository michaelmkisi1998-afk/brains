"""Monthly spending limits. Nothing is sent to Claude until the owner has set one in HQ."""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import Date, cast, func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ai.models import AiBudget, AiCall
from core import jobs, mail, switches
from core.database import new_id, transaction
from core.models import Job, User
from core.problems import Problem
from core.queue import count

THIS_MONTH = AiCall.created_at >= func.date_trunc("month", func.now(), "UTC")
NEAR = Decimal("0.8")
"""HQ is warned from this share of the limit."""


def limit(db: Session, scope: Literal["app", "account"], user: UUID | None = None) -> Decimal:
    """A person's own limit if they have one, or the one for every account. 0 if none is set."""
    query = select(AiBudget.monthly_limit_usd).where(AiBudget.scope == scope)
    query = query.where((AiBudget.user_id == user) | AiBudget.user_id.is_(None))
    return db.scalar(query.order_by(AiBudget.user_id.nulls_last()).limit(1)) or Decimal(0)


def set_limit(
    db: Session, scope: Literal["app", "account"], user: UUID | None, usd: Decimal
) -> None:
    row = insert(AiBudget).values(id=new_id(), scope=scope, user_id=user, monthly_limit_usd=usd)
    changed = {"monthly_limit_usd": row.excluded.monthly_limit_usd}
    db.execute(row.on_conflict_do_update(index_elements=["scope", "user_id"], set_=changed))


def spent(db: Session, user: UUID | None = None) -> Decimal:
    """This month, by one person or by everyone. Calls that are running count at their most."""
    query = select(func.coalesce(func.sum(AiCall.cost_usd), 0)).where(THIS_MONTH)
    return Decimal(db.scalar(query if user is None else query.where(AiCall.user_id == user)) or 0)


def reserve(db: Session, row: dict[str, Any], most: Decimal) -> UUID | Literal["app", "account"]:
    """Writes the call down at its highest possible cost. Or says which limit is in the way."""
    # One at a time, so that two calls cannot both take the last of the money.
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext('brains.ai.budget'))"))
    full: Literal["app", "account"] | None = None
    if spent(db) + most > limit(db, "app"):
        full = "app"
    elif spent(db, row["user_id"]) + most > limit(db, "account", row["user_id"]):
        full = "account"
    call = AiCall(id=new_id(), cost_usd=0 if full else most, **row)
    call.outcome = "over_budget" if full else "running"
    db.add(call)
    db.flush()
    return full or call.id


JOBS = ("audit", "issue_solution", "comment_solution", "mock_exam", "claim_check", "draft")
"""The jobs that a researcher starts and that ask Claude."""
MOST_WAITING = 5
"""For each person, so that nobody fills the queue that everyone shares."""
MOST_A_DAY = 100


def may_start(db: Session, user: UUID) -> None:
    """Before a new AI job. It is refused when this person has too many already."""
    # One at a time until the new job is saved, so that several at once cannot all find room.
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(f"brains.ai:{user}", 0))))
    waiting = select(func.count()).select_from(Job).where(Job.user_id == user, Job.kind.in_(JOBS))
    if (db.scalar(waiting.where(Job.status.in_(("queued", "running")))) or 0) >= MOST_WAITING:
        raise Problem(
            429,
            "ai_waiting",
            "Your other AI checks are not finished yet",
            f"BRAINS works on {MOST_WAITING} at a time for each person.",
            "Wait for one of them, then try again.",
            wait=60,
        )
    if count(f"ai:{user}", 86400) > MOST_A_DAY:
        raise Problem(
            429,
            "too_many_ai",
            "Too many AI checks today",
            f"You can start {MOST_A_DAY} a day.",
            "Try again tomorrow.",
            wait=86400,
        )


class Amount(BaseModel):
    usd: float
    calls: int


class DayUse(Amount):
    day: date


class TaskUse(Amount):
    task: str


class AiUse(BaseModel):
    """For HQ. Costs are our own count, from Claude's published prices."""

    app_limit_usd: float
    account_limit_usd: float
    spent_usd: float
    near_limit: bool
    days: list[DayUse]
    tasks: list[TaskUse]


def _near(now: Decimal, most: Decimal) -> bool:
    return most > 0 and now >= most * NEAR


def near_limit(db: Session) -> bool:
    return _near(spent(db), limit(db, "app"))


def warn(db: Session) -> None:
    """One email to the owner in the month that spending comes near the limit."""
    now, most = spent(db), limit(db, "app")
    if not _near(now, most):
        return
    name = f"ai_warning:{datetime.now(UTC):%Y-%m}"
    if not jobs.newest(db, name):
        jobs.start(db, "ai_warning", {"spent": f"{now:.2f}", "limit": f"{most:.2f}"}, dedupe=name)


@jobs.handles("ai_warning")
def _warn(job: Job) -> None:
    with transaction() as db:
        owners = list(db.scalars(select(User.email).where(User.is_owner, User.status == "active")))
    body = (
        f"BRAINS has spent ${job.input['spent']} on Claude this month. "
        f"The limit is ${job.input['limit']}.\n\n"
        "At the limit, checks and solutions wait until next month. Everything else goes on.\n"
        "You can change the limit in HQ, under Supply."
    )
    for email in filter(None, owners):
        mail.send(email, "BRAINS: AI spending is near its limit", body)


def use(db: Session) -> AiUse:
    cost, calls = func.sum(AiCall.cost_usd), func.count()
    day = cast(func.timezone("UTC", AiCall.created_at), Date)
    days = db.execute(select(day, cost, calls).where(THIS_MONTH).group_by(day).order_by(day))
    tasks = select(AiCall.task, cost, calls).where(THIS_MONTH).group_by(AiCall.task)
    most, now = limit(db, "app"), spent(db)
    return AiUse(
        app_limit_usd=float(most),
        account_limit_usd=float(limit(db, "account")),
        spent_usd=float(now),
        near_limit=_near(now, most),
        days=[DayUse(day=d, usd=float(u), calls=n) for d, u, n in days],
        tasks=[TaskUse(task=t, usd=float(u), calls=n) for t, u, n in db.execute(tasks)],
    )


class MyAi(BaseModel):
    """What one researcher may know: whether the AI can be asked now, and how much is left."""

    ready: bool
    used_percent: int


def mine(db: Session, user: UUID) -> MyAi:
    app, own = limit(db, "app"), limit(db, "account", user)
    if not switches.now(db).ai or not app or not own:
        return MyAi(ready=False, used_percent=0)
    part = spent(db, user) / own
    return MyAi(ready=part < 1 and spent(db) < app, used_percent=min(100, int(part * 100)))
