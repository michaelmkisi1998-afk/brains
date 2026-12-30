"""After a restore, repeats what happened to accounts since that backup. docs/deploy.md section 7.

python -m modules.hq.replay 2026-12-30T003000Z      shows what it would do
python -m modules.hq.replay 2026-12-30T003000Z yes  does it

It runs in a worker, before the API starts again. Safe to repeat.
"""

import sys
from collections import Counter
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from core import accounts
from core.activity import write_down
from core.database import transaction
from core.models import BlockedDevice, User
from modules.hq import markers, people, purge

EARLIER = timedelta(hours=1)
"""Something may have been saved just after the backup looked. Repeating too much does no harm."""


def _owner() -> UUID:
    with transaction() as db:
        # The database lets nobody but the owner change every account.
        id = db.scalar(select(User.id).where(User.is_owner))
    if not id:
        raise SystemExit("This database has no owner yet. Run the owner command first.")
    return id


def _hold(db: Session, user: User, action: markers.Action, at: datetime) -> bool:
    """False if the account is already so."""
    before = (user.banned_at, user.removed_at, user.is_admin)
    if action == "banned":
        user.banned_at = user.banned_at or at
    elif action == "ban_undone":
        user.banned_at = user.banned_by = user.ban_reason = None
        user.ban_reason_shown = False
    elif action == "removed":
        user.removed_at = user.removed_at or at
    elif action == "remove_undone":
        user.removed_at = user.removed_by = None
    elif action == "admin_ended":
        user.is_admin = False
    else:  # Its 30 days were already over, so the purge may take it now.
        user.removed_at = min(user.removed_at or at, at - people.UNDO_FOR - timedelta(minutes=1))
    user.status = "removed" if user.removed_at else "banned" if user.banned_at else "active"
    if before == (user.banned_at, user.removed_at, user.is_admin):
        return False
    db.flush()
    if user.status != "active":
        accounts.cut_off(db, user.id)
    if action == "banned":
        people.block_devices(db, user.id)
    elif action == "ban_undone":
        db.execute(delete(BlockedDevice).where(BlockedDevice.user_id == user.id))
    values = {"what": action}
    target = ("user", user.id)
    write_down(db, "account.replayed", actor=None, kind="system", target=target, details=values)
    return True


def replay(found: list[tuple[datetime, markers.Action, UUID]]) -> Counter[str]:
    owner, done = _owner(), Counter[str]()
    for at, action, id in found:
        with transaction(user=owner) as db:
            user = db.scalar(select(User).where(User.id == id).with_for_update())
            if not user or user.is_owner or user.status == "closed":
                done["not needed"] += 1  # It came after the backup, or is deleted already.
                continue
            done[action if _hold(db, user, action, at) else "not needed"] += 1
        if action == "deleted":
            purge.one(id)
    return done


def main(given: list[str]) -> int:
    try:
        backup = datetime.strptime(given[0], "%Y-%m-%dT%H%M%SZ").replace(tzinfo=UTC)
    except (IndexError, ValueError):
        sys.stderr.write("Give the backup's time as in its name, such as 2026-12-30T003000Z\n")
        return 2
    found, bad = markers.since(backup - EARLIER)
    for at, action, id in found:
        sys.stdout.write(f"{at:%Y-%m-%d %H:%M} {action} {id}\n")
    for name in bad:
        sys.stderr.write(f"Not a marker of ours, so it was left out: {name!r}\n")
    if given[1:] != ["yes"]:
        sys.stdout.write(f"{len(found)} to repeat. Nothing was changed. Add yes to do it.\n")
        return 1 if bad else 0
    done = replay(found)
    sys.stdout.write("Done. " + ", ".join(f"{n} {what}" for what, n in sorted(done.items())) + "\n")
    with transaction() as db:
        people_left = db.scalar(select(func.count()).where(User.status == "active"))
    sys.stdout.write(f"{people_left} active accounts.\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
