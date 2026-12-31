"""Files that BRAINS made and that are too large for memory. A job writes one to the disk first.

A stopped job leaves nothing behind that anyone could find: each try has a key of its own, and the
row is saved in the same moment as the result. The try that wins clears the keys of the others.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from hashlib import file_digest
from typing import IO, Literal
from uuid import UUID, uuid5

from sqlalchemy import insert
from sqlalchemy.orm import Session

from core import store
from core.files import LARGE
from core.models import File
from core.problems import Problem, not_found
from core.store import Link

LargeType = Literal["xlsx", "zip"]


@dataclass(frozen=True)
class Stored:
    id: UUID
    key: str
    size: int
    digest: bytes


def _place(project: UUID, name: str, attempt: int) -> tuple[UUID, str]:
    id = uuid5(project, f"{name} {attempt}")
    return id, f"files/{project}/{id}"


def keep(project: UUID, name: str, attempt: int, file: IO[bytes]) -> Stored:
    """Call it outside a transaction, as it may be slow. `add` makes it findable."""
    size = file.seek(0, 2)
    file.seek(0)
    digest = file_digest(file, "sha256").digest()  # pyright: ignore[reportArgumentType]
    id, key = _place(project, name, attempt)
    store.delete(key)  # If the same try was stopped before, nothing points at what it left.
    store.write_file_once(key, file, digest)
    return Stored(id, key, size, digest)


def forget(project: UUID, name: str, attempts: Iterable[int]) -> None:
    for attempt in attempts:
        store.delete(_place(project, name, attempt)[1])


def add(db: Session, project: UUID, kept: Stored, type: LargeType, *, sensitive: bool) -> None:
    row = {"id": kept.id, "project_id": project, "kind": "export", "storage_key": kept.key}
    row |= {"media_type": LARGE[type], "size": kept.size, "sha256": kept.digest}
    row |= {"sensitivity": "sensitive" if sensitive else "project", "status": "clean"}
    db.execute(insert(File).values(row))


def download(db: Session, project: UUID, id: UUID, name: str) -> Link:
    """For the module that made it, after it has checked who asks."""
    file = db.get(File, id)
    if not file or file.project_id != project or file.media_type not in LARGE.values():
        raise not_found()
    if file.status != "clean":
        raise Problem(409, "file_not_ready", "This file cannot be downloaded")
    [ending] = [f".{type}" for type, media in LARGE.items() if media == file.media_type]
    return store.download_link(file.storage_key, name, file.media_type, ending)
