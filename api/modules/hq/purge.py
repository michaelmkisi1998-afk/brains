"""Deletes removed accounts for good, 30 days after they were removed, and old records.

It works as the brains_privacy role, the only one that can delete. That role can blank a person's
details, but never write others in their place.
"""

import logging
from functools import lru_cache
from uuid import UUID

from sqlalchemy import Engine, create_engine, func, select, text
from sqlalchemy.orm import Session

from core import jobs, store
from core.accounts import email_jobs
from core.activity import write_down
from core.models import Job, User
from core.settings import PrivacySettings
from modules.hq import markers
from modules.hq.people import UNDO_FOR

log = logging.getLogger(__name__)
KIND = "purge_accounts"

THEIRS = (
    "SELECT project_id FROM project_members "
    "WHERE user_id = :u AND role = 'owner' AND revoked_at IS NULL"
)
"""Not a project that was handed to someone else."""
OPERATORS = f"SELECT user_id FROM enumerators WHERE project_id IN ({THEIRS})"  # noqa: S608
"""Accounts of these projects alone. They hold a name, so they go with the project."""
CLOSED = (
    "SET status = 'closed', email = NULL, password_hash = NULL, full_name = NULL, "
    "ban_reason = NULL, email_verified_at = NULL, totp_secret_enc = NULL, totp_on_at = NULL, "
    "totp_last_step = NULL"
)
ROWS = (
    *(
        f"DELETE FROM {table} WHERE user_id IN ({OPERATORS})"  # noqa: S608
        for table in ("sessions", "one_time_tokens", "admin_reasons")
    ),
    f"UPDATE users {CLOSED} WHERE id IN ({OPERATORS})",
    f"DELETE FROM projects WHERE id IN ({THEIRS})",  # noqa: S608
    "DELETE FROM devices WHERE user_id = ANY(:o)",
    # One operator alone: the records stay with the study, and so does the phone that sent them.
    "UPDATE enumerators SET display_name = 'Removed operator' WHERE user_id = :u",
    "DELETE FROM project_members WHERE user_id = :u",
    "DELETE FROM jobs WHERE user_id = :u OR dedupe_key = ANY(:j)",
    "DELETE FROM support_requests WHERE user_id = :u",
    "DELETE FROM invitations WHERE email = :e",
    "DELETE FROM idempotency_keys WHERE user_id = :u",
    "DELETE FROM login_events WHERE user_id = :u OR typed_email = :e",
    "DELETE FROM sessions WHERE user_id = :u",
    "DELETE FROM one_time_tokens WHERE user_id = :u",
    "DELETE FROM recovery_codes WHERE user_id = :u",
    "DELETE FROM blocked_devices WHERE user_id = :u",
    "DELETE FROM admin_reasons WHERE user_id = :u",
    f"UPDATE users {CLOSED} WHERE id = :u",
)

OLD = (
    "DELETE FROM jobs WHERE finished_at < now() - interval '90 days'",
    "DELETE FROM error_events WHERE created_at < now() - interval '90 days'",
    "DELETE FROM sessions WHERE expires_at < now() - interval '30 days'",
    "DELETE FROM one_time_tokens WHERE expires_at < now() - interval '30 days'",
    "DELETE FROM login_events WHERE created_at < now() - interval '12 months'",
)
"""Kept only as long as they are useful."""


@lru_cache
def privacy_engine() -> Engine:
    return create_engine(
        PrivacySettings().privacy_url.get_secret_value(),  # pyright: ignore[reportCallIssue]
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={"prepare_threshold": None},
    )


@jobs.handles(KIND, "slow")
def purge(_: Job) -> None:
    due = select(User.id).where(User.status == "removed", User.removed_at < func.now() - UNDO_FOR)
    with Session(privacy_engine()) as db, db.begin():
        for sql in OLD:
            db.execute(text(sql))
        waiting = db.scalars(due).all()
    failed = 0
    for id in waiting:
        try:
            one(id)
        except Exception:
            # One account that cannot be deleted yet must not hold up the others.
            log.exception("Could not delete a removed account")
            failed += 1
    if failed:
        raise RuntimeError(f"{failed} accounts are not deleted yet")


def one(id: UUID) -> None:
    with Session(privacy_engine()) as db, db.begin():
        user = db.scalar(
            select(User)
            .where(User.id == id, User.status == "removed")
            .where(User.removed_at < func.now() - UNDO_FOR)
            .with_for_update()
        )
        if not user:
            return
        who = {"u": id, "e": user.email, "j": email_jobs(user.email or "")}
        # Asked now, because the projects that lead to them go before their phones do.
        who["o"] = list(db.scalars(text(OPERATORS), {"u": id}))
        # The files first. If this stops halfway, the rows are still here to start again from.
        keys = text(f"SELECT storage_key FROM files WHERE project_id IN ({THEIRS})")  # noqa: S608
        for key in db.scalars(keys, {"u": id}).all():
            store.delete(key)
        # A job that was killed may have left a file that no row knows.
        for project in db.scalars(text(THEIRS), {"u": id}).all():
            store.delete_all(f"files/{project}/")
        for sql in ROWS:
            db.execute(text(sql), {k: v for k, v in who.items() if f":{k}" in sql})
        write_down(db, "account.deleted", actor=None, kind="system", target=("user", id))
        markers.deleted(id)
    log.info("Deleted a removed account")
