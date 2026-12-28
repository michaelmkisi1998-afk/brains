"""Deletes removed accounts for good, 30 days after they were removed.

It works as the brains_privacy role, the only one that can delete. That role can blank a person's
details, but never write others in their place.
"""

import logging
from functools import lru_cache
from uuid import UUID

from sqlalchemy import Engine, create_engine, func, select, text
from sqlalchemy.orm import Session

from core import jobs, store
from core.activity import write_down
from core.models import Job, User
from core.settings import PrivacySettings
from modules.hq.people import UNDO_FOR

log = logging.getLogger(__name__)
KIND = "purge_accounts"

THEIRS = (
    "SELECT project_id FROM project_members "
    "WHERE user_id = :u AND role = 'owner' AND revoked_at IS NULL"
)
"""Not a project that was handed to someone else."""
ROWS = (
    f"DELETE FROM projects WHERE id IN ({THEIRS})",  # noqa: S608
    "DELETE FROM project_members WHERE user_id = :u",
    "DELETE FROM jobs WHERE user_id = :u",
    "DELETE FROM idempotency_keys WHERE user_id = :u",
    "DELETE FROM login_events WHERE user_id = :u OR typed_email = :e",
    "DELETE FROM sessions WHERE user_id = :u",
    "DELETE FROM one_time_tokens WHERE user_id = :u",
    "DELETE FROM recovery_codes WHERE user_id = :u",
    "DELETE FROM blocked_devices WHERE user_id = :u",
    "DELETE FROM admin_reasons WHERE user_id = :u",
    "UPDATE users SET status = 'closed', email = NULL, password_hash = NULL, full_name = NULL, "
    "ban_reason = NULL, email_verified_at = NULL, totp_secret_enc = NULL, totp_on_at = NULL, "
    "totp_last_step = NULL WHERE id = :u",
)


@lru_cache
def _engine() -> Engine:
    return create_engine(
        PrivacySettings().privacy_url.get_secret_value(),  # pyright: ignore[reportCallIssue]
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={"prepare_threshold": None},
    )


@jobs.handles(KIND, "slow")
def purge(_: Job) -> None:
    due = select(User.id).where(User.status == "removed", User.removed_at < func.now() - UNDO_FOR)
    with Session(_engine()) as db:
        waiting = db.scalars(due).all()
    for id in waiting:
        _one(id)


def _one(id: UUID) -> None:
    with Session(_engine()) as db, db.begin():
        user = db.scalar(
            select(User)
            .where(User.id == id, User.status == "removed")
            .where(User.removed_at < func.now() - UNDO_FOR)
            .with_for_update()
        )
        if not user:
            return
        who = {"u": id, "e": user.email}
        # The files first. If this stops halfway, the rows are still here to start again from.
        keys = text(f"SELECT storage_key FROM files WHERE project_id IN ({THEIRS})")  # noqa: S608
        for key in db.scalars(keys, {"u": id}).all():
            store.delete(key)
        for sql in ROWS:
            db.execute(text(sql), {k: v for k, v in who.items() if f":{k}" in sql})
        write_down(db, "account.deleted", actor=None, kind="system", target=("user", id))
    log.info("Deleted a removed account")
