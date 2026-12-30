"""After a restore, repeats what happened to accounts since that backup. docs/deploy.md section 7.

python -m modules.hq.replay 2026-12-30T003000Z      shows what it would do
python -m modules.hq.replay 2026-12-30T003000Z yes  does it

It runs in a worker, before the API starts again. Safe to repeat.
"""

import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from core import accounts
from core.activity import write_down
from core.database import transaction
from core.models import BlockedDevice, User
from modules.hq import markers, people, purge
from modules.hq.markers import Marker

EARLIER = timedelta(hours=1)
"""Something may have been saved just after the backup looked. Repeating too much does no harm."""


def _owner() -> UUID:
    with transaction() as db:
        # The database lets nobody but the owner change every account.
        id = db.scalar(select(User.id).where(User.is_owner))
    if not id:
        raise SystemExit("This database has no owner yet. Run the owner command first.")
    return id


def _hold(db: Session, user: User, marker: Marker) -> bool:
    """False if the account is already so."""
    action = marker.action
    before = (user.banned_at, user.removed_at, user.is_admin)
    if action == "banned":
        user.banned_at = user.banned_at or marker.at
    elif action == "ban_undone":
        user.banned_at = user.banned_by = user.ban_reason = None
        user.ban_reason_shown = False
    elif action == "removed":
        # A late one starts its 30 days when the store got it. Otherwise a name with an old time
        # would make a deletion possible today.
        user.removed_at = user.removed_at or (marker.saved if marker.late else marker.at)
    elif action == "remove_undone":
        user.removed_at = user.removed_by = None
    elif action == "admin_ended":
        user.is_admin = False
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


@dataclass
class Result:
    done: Counter[str] = field(default_factory=Counter[str])
    refused: list[UUID] = field(default_factory=list[UUID])
    """Deletions of an account that was not removed 30 days before."""
    may_return: set[UUID] = field(default_factory=set[UUID])
    """Banned, but they joined after the backup, so nothing here holds the ban."""


def _one(owner: UUID, marker: Marker, result: Result) -> None:
    deletes = marker.action == "deleted"
    with transaction(user=owner) as db:
        user = db.scalar(select(User).where(User.id == marker.user).with_for_update())
        if not user:
            result.done["no such account"] += 1
            if marker.action == "banned":
                result.may_return.add(marker.user)
            elif marker.action in ("ban_undone", "deleted"):
                result.may_return.discard(marker.user)
            return
        if user.is_owner:
            result.done["left alone, as it is the owner"] += 1
            return
        if user.status == "closed":
            result.done["already done"] += 1
            return
        if not deletes:
            result.done[marker.action if _hold(db, user, marker) else "already done"] += 1
            return
        # The backup or an earlier marker must agree. No marker deletes anyone by itself.
        if not user.removed_at or user.removed_at > marker.at - people.UNDO_FOR:
            result.refused.append(user.id)
            return
    purge.one(marker.user)
    result.done["deleted"] += 1


def replay(found: list[Marker]) -> Result:
    owner, result = _owner(), Result()
    for marker in found:
        _one(owner, marker, result)
    return result


def main(given: list[str]) -> int:
    try:
        backup = datetime.strptime(given[0], "%Y-%m-%dT%H%M%SZ").replace(tzinfo=UTC)
    except (IndexError, ValueError):
        sys.stderr.write("Give the backup's time as in its name, such as 2026-12-30T003000Z\n")
        return 2
    say, warn = sys.stdout.write, sys.stderr.write
    found, bad = markers.since(backup - EARLIER)
    for marker in found:
        say(f"{marker.at:%Y-%m-%d %H:%M} {marker.action} {marker.user}\n")
        if marker.late:
            warn(f"WARNING: written late, at {marker.saved:%Y-%m-%d %H:%M}. Is this one ours?\n")
    for name in bad:
        warn(f"Not signed by us or not possible, so it was left out: {name!r}\n")
    if bad and not found:
        warn("STOPPED. No record is signed with this BRAINS_ENCRYPTION_KEY. Is it the old one?\n")
        return 1
    if given[1:] != ["yes"]:
        say(f"{len(found)} to repeat. Nothing was changed. Add yes to do it.\n")
        return 1 if bad else 0
    result = replay(found)
    counts = [f"{n} {what}" for what, n in sorted(result.done.items())]
    say(f"Done. {', '.join(counts) or 'Nothing to do'}\n")
    for id in sorted(result.may_return):
        say(f"Banned, but not in this backup, so they can join again: {id}\n")
    for id in result.refused:
        warn(f"NOT deleted: {id}. It was not removed 30 days before. Look at it in HQ\n")
    if result.refused:
        say(f"{len(result.refused)} deletions refused. Someone may have planted them.\n")
    with transaction() as db:
        people_left = db.scalar(select(func.count()).where(User.status == "active"))
    say(f"{people_left} active accounts.\n")
    return 1 if bad or result.refused else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
