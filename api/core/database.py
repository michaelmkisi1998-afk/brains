"""One request or job is one transaction, and it names the person and project it works for."""

import logging
import os
import time
from collections.abc import Callable, Generator
from contextlib import contextmanager
from functools import lru_cache
from threading import Lock
from uuid import UUID

from sqlalchemy import Engine, MetaData, Text, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session

from core.problems import Problem
from core.settings import settings

log = logging.getLogger(__name__)


class Base(DeclarativeBase):
    type_annotation_map = {str: Text}  # noqa: RUF012
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
        }
    )


_last = 0
_one_at_a_time = Lock()


def new_id() -> UUID:
    """UUIDv7: sorts by time, and can be made without the database.

    The clock may stand still for some milliseconds, so each ID is also later than the one before
    it from this program. Lists that are sorted by ID then keep the order they were made in.
    """
    global _last
    with _one_at_a_time:
        # 48 bits of milliseconds and 12 of their parts.
        _last = max(time.time_ns() * 4096 // 1_000_000, _last + 1)
        now = _last
    chance = int.from_bytes(os.urandom(8)) >> 2
    return UUID(int=(now >> 12) << 80 | 7 << 76 | (now & 0xFFF) << 64 | 0b10 << 62 | chance)


@lru_cache
def engine() -> Engine:
    # Neon's pooler gives each transaction any free connection, so nothing may be kept on one.
    return create_engine(
        settings().database_url.get_secret_value(),
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={"prepare_threshold": None},
    )


def work_as(db: Session, *, user: UUID | None = None, project: UUID | None = None) -> None:
    """Row security shows only what this person and project may see, until the transaction ends."""
    if user:
        db.info["user"] = user
    for name, value in (("app.user_id", user), ("app.project_id", project)):
        if value:
            db.execute(text("SELECT set_config(:n, :v, true)"), {"n": name, "v": str(value)})


def after_commit(db: Session, action: Callable[[], None]) -> None:
    db.info.setdefault("after_commit", []).append(action)


@contextmanager
def transaction(
    *, user: UUID | None = None, project: UUID | None = None, steady: bool = False
) -> Generator[Session]:
    """`steady` is for reading much in many steps: every step sees the database as it was at the
    first one, whatever others save in between."""
    kept: Problem | None = None
    with Session(engine(), expire_on_commit=False) as db:
        with db.begin():
            if steady:
                db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
            work_as(db, user=user, project=project)
            try:
                yield db
            except Problem as problem:
                if not problem.keep:
                    raise
                kept = problem  # Refused, but what was written down must be saved.
        for action in db.info.get("after_commit", []):
            try:
                action()
            except Exception:
                log.exception("A step after saving failed")
    if kept:
        raise kept
