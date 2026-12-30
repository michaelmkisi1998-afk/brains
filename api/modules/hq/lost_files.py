"""Finds files in the store that BRAINS does not know. After a restore, they are the newer ones.

    python -m modules.hq.lost_files        shows them
    python -m modules.hq.lost_files yes    deletes them for good

They may be someone's data, and nobody can open or delete them in BRAINS any more. It runs in
worker-slow, which alone may see the files of every project."""

import sys
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from core import store
from core.activity import write_down
from core.models import File
from modules.hq.purge import privacy_engine

PLACE = "files/"
"""The other places are emptied by the store's own rules."""
YOUNG = timedelta(hours=24)
"""A file is stored a moment before its row is saved, so a new one may only be on its way."""


def find() -> dict[str, datetime]:
    # The store first. A file that arrives while this runs is then in neither list, or in both.
    there = store.names(PLACE)
    with Session(privacy_engine()) as db:
        known = set(db.scalars(select(File.storage_key)))
    if there and not known:
        # Far more likely the wrong database than a store full of lost files.
        raise SystemExit("This database knows no files at all. Is it the right one?")
    old = datetime.now(UTC) - YOUNG
    return {key: saved for key, saved in there.items() if key not in known and saved < old}


def main(given: list[str]) -> int:
    lost = find()
    for key, saved in lost.items():
        sys.stdout.write(f"{saved:%Y-%m-%d %H:%M} {key}\n")
    if not lost or given != ["yes"]:
        more = " Nothing was deleted. Add yes to delete them for good." if lost else ""
        sys.stdout.write(f"{len(lost)} lost files.{more}\n")
        return 0
    for key in lost:
        store.delete(key)
    with Session(privacy_engine()) as db, db.begin():
        details = {"files": len(lost)}
        write_down(db, "files.lost_deleted", actor=None, kind="system", details=details)
    sys.stdout.write(f"{len(lost)} lost files are deleted.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
