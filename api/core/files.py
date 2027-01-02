"""Uploaded files, from the first request to a permanent original that never changes.

waiting:  the browser has a link, and the file goes to the waiting area
scanning: a job checks it in the sandbox
clean:    a permanent copy is kept, and can be downloaded
rejected: it was deleted, and the reason is kept
"""

import logging
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Any
from uuid import UUID, uuid4, uuid5

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from core import jobs, store, switches
from core.activity import write_down
from core.database import new_id, transaction
from core.models import File, Job
from core.problems import Problem, not_found
from core.queue import count
from core.sandbox import FileType, MediaType, Reason, check_file
from core.store import Link

log = logging.getLogger(__name__)

MEDIA: dict[FileType, str] = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pdf": "application/pdf",
}
TYPES: dict[str, FileType] = {media: type for type, media in MEDIA.items()}
LARGE: dict[str, str] = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "zip": "application/zip",
}
"""Only for files that BRAINS made. Nobody can send one. See core/large_files.py."""
FieldType = FileType | MediaType
FIELD_MEDIA: dict[FieldType, str] = {
    **MEDIA,
    **{"jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp", "heic": "image/heic"},
    **{"m4a": "audio/mp4", "3gp": "audio/3gpp", "mp3": "audio/mpeg", "wav": "audio/wav"},
    **{"ogg": "audio/ogg", "amr": "audio/amr"},
}
FIELD_TYPES: dict[str, FieldType] = {media: type for type, media in FIELD_MEDIA.items()}
MOST_BYTES = 50 * 1024 * 1024
MOST_A_DAY = 100
"""New files for each person, because anyone can make many projects."""
MOST_BYTES_A_DAY = 1024 * 1024 * 1024
"""That one person may promise. What really arrives from everyone may be 20 times as much."""
MOST_FIELD_BYTES_A_DAY = 2 * 1024 * 1024 * 1024
"""For each operator, with all their phones."""
MOST_FIELD_FILES_A_DAY = 1000
MOST_FIELD_UNFINISHED = 50
"""Both for each operator too."""
MOST_PROJECT_FIELD_UNFINISHED = 500
MOST_OWNER_FIELD_FILES_A_DAY = 10_000
MOST_OWNER_FIELD_BYTES_A_DAY = 5 * 1024 * 1024 * 1024
"""For one researcher, with every study and operator."""
MOST_FIELD_BYTES_OF_ALL = 40 * 1024 * 1024 * 1024
"""In a day. Counted apart, so that photos from the field never stop a chapter from arriving."""
MOST_UNFINISHED = 10
"""For each project, so that one person cannot fill the store or the queue."""
ABANDONED = timedelta(hours=2)
"""A link starts an upload for 5 minutes only, but a slow line may need long to finish it."""
GIVE_UP = timedelta(hours=24)
CHECK_AGAIN = timedelta(minutes=10)
"""A failed check has had three tries, so asking again at once would only hold up others."""

SEND_AGAIN = "Send it again."
WRONG_MEDIA = "This is not the type of file that the phone says it is."
REASONS: dict[Reason, str] = {
    "wrong_type": "This is not the type of file that it says it is. Save it as Word or PDF.",
    "old_word": "This is an older Word file (.doc). Open it in Word and save it as .docx.",
    "broken": "This file is damaged or not complete. Save it again and send the new copy.",
    "encrypted": "This file is locked with a password. Remove the password and send it again.",
    "macros": "This file has macros, which are small programs. Save it without them, as .docx.",
    "active": "This PDF holds a program or another file. Open it, print it to a new PDF, "
    "and send that.",
    "remote": "This file loads something from another computer when it opens, such as a template. "
    "In Word, remove the link or save the text in a new document, then send that.",
    "bomb": "This file unpacks to far more than its size. It is not safe to open.",
    "nested": "This file has another file hidden inside it. Remove it and send the file again.",
    "names": "This file has parts with unsafe names. Save it again in Word and send the new copy.",
    "virus": "The virus scanner found something harmful in this file.",
}


def _find(db: Session, project: UUID, id: UUID, *, lock: bool = False) -> File | None:
    query = select(File).where(File.project_id == project, File.id == id)
    return db.scalar(query.with_for_update() if lock else query)


def get(db: Session, project: UUID, id: UUID, *, lock: bool = False) -> File:
    """What a phone recorded is not found here, because its record says who may open it. Nor are
    exported records, for the same reason."""
    file = _find(db, project, id, lock=lock)
    if file and file.kind != "field" and file.media_type not in LARGE.values():
        return file
    raise not_found()


def _waiting(upload: UUID) -> str:
    return f"waiting/{upload}"


def ask(
    db: Session, project: UUID, user: UUID, name: str, type: FileType, size: int, digest: bytes
) -> tuple[File, Link | None]:
    """A link for sending one file. No link if this project already has it."""
    if size > MOST_BYTES:
        most = MOST_BYTES // 1024 // 1024
        raise Problem(413, "file_too_large", "This file is too large", f"The most is {most} MB.")
    # One at a time for each project, so that the limit holds and one file gets one row.
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(f"files:{project}", 0))))
    live = select(File).where(File.project_id == project, File.kind == "original")
    file = db.scalar(
        live.where(File.sha256 == digest, File.status.in_(("waiting", "scanning", "clean")))
    )
    if file and file.status != "waiting":
        return file, None
    switches.need(db, "imports")
    promised = {"original_name": name, "media_type": MEDIA[type], "size": size}
    if file:
        if size > file.size:
            _limit_bytes(user, size - file.size)
        if not _still_waiting(db, file, promised):
            return file, None
    else:
        unfinished = live.where(File.status.in_(("waiting", "scanning"))).subquery()
        if (db.scalar(select(func.count()).select_from(unfinished)) or 0) >= MOST_UNFINISHED:
            raise Problem(
                429,
                "too_many_uploads",
                "Too many files are on their way",
                f"A project can have {MOST_UNFINISHED} unfinished uploads.",
                "Finish or wait for the others first.",
                wait=600,
            )
        if count(f"files:{user}", 86400) > MOST_A_DAY:
            raise _too_much()
        _limit_bytes(user, size)
        _limit_everyone("file_bytes", 20 * MOST_BYTES_A_DAY)
        file = _add(db, project, user, {"kind": "original", "sha256": digest, **promised})
    return file, store.upload_link(file.storage_key, size)


def _still_waiting(db: Session, file: File, promised: dict[str, Any]) -> bool:
    """Always writes, which moves updated_at and so gives the new link its full time."""
    db.execute(
        update(File)
        .where(File.project_id == file.project_id, File.id == file.id)
        .where(File.status == "waiting")
        .values(promised)
    )
    db.refresh(file)
    return file.status == "waiting"  # Another request may have completed it a moment ago.


def _limit_everyone(name: str, most: int) -> None:
    """Only what arrived counts. Otherwise a few people could block everyone with promises."""
    if count(name, 86400, 0) > most:
        log.warning("Everyone together has sent the most that is allowed in a day")
        raise Problem(
            *(503, "uploads_paused", "Uploads are paused", "BRAINS has received too many today."),
            wait=3600,
        )


def _add(db: Session, project: UUID, user: UUID, values: dict[str, Any]) -> File:
    upload = uuid4()
    file = File(id=new_id(), project_id=project, **values)
    file.storage_key, file.created_by = _waiting(upload), user
    db.add(file)
    db.flush()
    db.refresh(file)
    write_down(db, "file.asked", actor=user, project=project, target=("file", file.id))
    _tidy_later(db, project, file.id, upload)
    return file


def ask_field(
    db: Session,
    project: UUID,
    user: UUID,
    last: UUID | None,
    type: FieldType,
    size: int,
    digest: bytes,
    *,
    owner: UUID | None,
    sensitive: bool,
) -> tuple[File, Link | None]:
    """A link for what a phone recorded. `last` is the try before this one, if there was one. The
    caller holds a lock, so that there is one file for each place that it is used. `owner` is the
    researcher, who has a limit for all their studies together."""
    if size > MOST_BYTES:
        most = MOST_BYTES // 1024 // 1024
        raise Problem(413, "file_too_large", "This file is too large", f"The most is {most} MB.")
    file = _find(db, project, last) if last else None
    if file and (file.status in ("scanning", "clean") or refused_for_good(file)):
        # A photo with the wrong name for its type is still a good photo.
        renamed = file.reject_reason == WRONG_MEDIA and file.media_type != FIELD_MEDIA[type]
        if not renamed:
            return file, None
    promised = {"media_type": FIELD_MEDIA[type], "size": size}
    waiting = file is not None and file.status == "waiting"
    if not waiting:
        _limit_unfinished(db, project, user)
    more = max(size - file.size, 0) if file and waiting else size
    _limit_field(
        (f"field_files:{user}", 0 if waiting else 1, MOST_FIELD_FILES_A_DAY),
        (f"field_files_owner:{owner}", 0 if waiting else 1, MOST_OWNER_FIELD_FILES_A_DAY),
        (f"field_bytes:{user}", more, MOST_FIELD_BYTES_A_DAY),
        (f"field_bytes_owner:{owner}", more, MOST_OWNER_FIELD_BYTES_A_DAY),
    )
    if file and waiting and _still_waiting(db, file, promised):
        return file, store.upload_link(file.storage_key, size)
    _limit_everyone("field_bytes", MOST_FIELD_BYTES_OF_ALL)
    level = "sensitive" if sensitive else "project"
    file = _add(
        *(db, project, user),
        {"kind": "field", "sha256": digest, "sensitivity": level, **promised},
    )
    return file, store.upload_link(file.storage_key, size)


def _limit_unfinished(db: Session, project: UUID, user: UUID) -> None:
    unfinished = select(File.id).where(File.kind == "field", File.project_id == project)
    unfinished = unfinished.where(File.status.in_(("waiting", "scanning")))
    for query, most in (
        (unfinished.where(File.created_by == user), MOST_FIELD_UNFINISHED),
        (unfinished, MOST_PROJECT_FIELD_UNFINISHED),
    ):
        if len(db.scalars(query.limit(most)).all()) < most:
            continue
        raise Problem(
            *(429, "too_many_uploads", "Many files are still being checked"),
            "They are safe on the phone.",
            "Send the rest in a few minutes.",
            wait=120,
        )


def _limit_field(*limits: tuple[str, int, int]) -> None:
    """All or nothing: what is refused does not count, because a smaller file may still fit."""
    counted = [(name, more, count(name, 86400, more) <= most) for name, more, most in limits]
    if all(fits for _, _, fits in counted):
        return
    for name, more, _ in counted:
        count(name, 86400, -more)
    raise Problem(
        *(429, "too_many_uploads", "Too many files today", "They are safe on the phone."),
        "Send the rest tomorrow.",
        wait=86400,
    )


def refused_for_good(file: File) -> bool:
    """The file itself is bad. If not, it only did not arrive, and may be sent again."""
    return file.status == "rejected" and file.reject_reason in {*REASONS.values(), WRONG_MEDIA}


def _too_much() -> Problem:
    return Problem(
        429,
        "too_many_uploads",
        "Too many files today",
        f"You can send {MOST_A_DAY} new files a day, and 1 GB in all.",
        "Try again tomorrow.",
        wait=86400,
    )


def _limit_bytes(user: UUID, size: int) -> None:
    if count(f"file_bytes:{user}", 86400, size) > MOST_BYTES_A_DAY:
        count(f"file_bytes:{user}", 86400, -size)  # A smaller file may still fit.
        raise _too_much()


def _tidy_later(db: Session, project: UUID, id: UUID, upload: UUID) -> None:
    data = {"file": str(id), "upload": str(upload)}
    jobs.start(db, "file_tidy", data, project=project, after=ABANDONED)


def _check_name(id: UUID) -> str:
    return f"file_check:{id}"


def _start_check(db: Session, project: UUID, file: File, user: UUID | None = None) -> None:
    data = {"file": str(file.id), "upload": file.storage_key.removeprefix("waiting/")}
    kind = "field_check" if file.kind == "field" else "file_check"
    jobs.start(db, kind, data, user=user, project=project, dedupe=_check_name(file.id))


def complete(db: Session, project: UUID, user: UUID, id: UUID) -> File:
    """The browser says that it sent the file. Nothing it says is believed until the check."""
    return _sent(db, project, user, get(db, project, id, lock=True))


def complete_field(db: Session, project: UUID, user: UUID, id: UUID) -> File:
    if file := _find(db, project, id, lock=True):
        return _sent(db, project, user, file)
    raise not_found()


def _sent(db: Session, project: UUID, user: UUID, file: File) -> File:
    id = file.id
    if file.status == "waiting":
        file.status = "scanning"
        db.flush()
        db.refresh(file)
        write_down(db, "file.sent", actor=user, project=project, target=("file", id))
        _start_check(db, project, file, user)
    elif file.status == "scanning":
        tried = select(Job.id).where(Job.dedupe_key == _check_name(id))
        if not db.scalar(tried.where(Job.created_at > datetime.now(UTC) - CHECK_AGAIN).limit(1)):
            _start_check(db, project, file, user)
    return file


def every(db: Session, project: UUID) -> list[File]:
    """The newest uploads, so that one can be found again on another computer."""
    query = select(File).where(File.project_id == project, File.kind == "original")
    return list(db.scalars(query.order_by(File.created_at.desc(), File.id.desc()).limit(100)))


def show(db: Session, project: UUID, id: UUID) -> File:
    file = get(db, project, id)
    if file.status == "scanning":
        jobs.look(db, _check_name(id))
    return file


def download(db: Session, project: UUID, id: UUID, name: str = "") -> Link:
    file = get(db, project, id)
    if file.status != "clean":
        raise Problem(409, "file_not_ready", "This file cannot be downloaded", _why_not(file))
    ending = f".{TYPES[file.media_type]}"
    return store.download_link(
        file.storage_key, name or file.original_name or "", file.media_type, ending
    )


def download_field(db: Session, project: UUID, id: UUID, name: str) -> Link:
    """For the module that knows the record, after it has checked who asks."""
    file = _find(db, project, id)
    if not file or file.kind != "field":
        raise not_found()
    if file.status != "clean":
        raise Problem(409, "file_not_ready", "This file cannot be downloaded", _why_not(file))
    ending = f".{FIELD_TYPES[file.media_type]}"
    return store.download_link(file.storage_key, name, file.media_type, ending)


def _why_not(file: File) -> str:
    return file.reject_reason or "It has not been checked yet."


def read_kept(file: File) -> bytes:
    """The bytes of a clean file, for a job. Call it after the transaction, as it may be slow."""
    data = store.read(file.storage_key, file.size) if file.status == "clean" else None
    if data is None or sha256(data).digest() != file.sha256:
        raise store.StoreError("The file is not there, or is not what was kept")
    return data


def picture_id(project: UUID, data: bytes) -> UUID:
    """The same picture in one project always has the same ID, so keeping it twice is safe."""
    return uuid5(project, sha256(data).hexdigest())


def keep_picture(project: UUID, data: bytes) -> UUID:
    """Only for pictures that the sandbox has made again."""
    media = "image/png" if data.startswith(b"\x89PNG") else "image/jpeg"
    return _keep(project, picture_id(project, data), data, "media", media)


def keep_export(project: UUID, data: bytes, type: FileType) -> UUID:
    """Only for files that BRAINS made itself."""
    id = uuid5(project, f"export {sha256(data).hexdigest()}")
    return _keep(project, id, data, "export", MEDIA[type])


def _keep(project: UUID, id: UUID, data: bytes, kind: str, media: str) -> UUID:
    """Store first, then the row, so that a row never points to nothing."""
    key = f"files/{project}/{id}"
    store.write_once(key, data)
    row = {"id": id, "project_id": project, "kind": kind, "storage_key": key}
    row |= {"media_type": media, "size": len(data), "sha256": sha256(data).digest()}
    with transaction(project=project) as db:
        db.execute(insert(File).values(**row, status="clean").on_conflict_do_nothing())
    return id


def pictures(db: Session, project: UUID, ids: set[UUID]) -> set[UUID]:
    """Which of these are pictures in this project."""
    ours = (File.project_id == project, File.kind == "media", File.status == "clean")
    return set(db.scalars(select(File.id).where(*ours, File.id.in_(ids))))


def picture_files(db: Session, project: UUID, ids: set[UUID]) -> list[File]:
    rows = [get(db, project, id) for id in pictures(db, project, ids)]
    if len(rows) != len(ids):
        raise store.StoreError("A picture is missing")
    return rows


def picture_link(db: Session, project: UUID, id: UUID) -> Link:
    if not pictures(db, project, {id}):
        raise not_found()
    file = get(db, project, id)
    ending = ".png" if file.media_type == "image/png" else ".jpg"
    return store.download_link(file.storage_key, "picture", file.media_type, ending)


@jobs.handles("field_check", "slow")
@jobs.handles("file_check", "slow")
def _check(job: Job) -> None:
    """Every step can be repeated, because the worker may stop after any of them."""
    project, id = _place(job)
    with transaction(project=project) as db:
        file = _find(db, project, id)
    if file and file.status == "scanning":
        data = store.read(file.storage_key, file.size)
        everyone = "field_bytes" if file.kind == "field" else "file_bytes"
        count(everyone, 86400, len(data or b""))
        reason = _reason(file, data)
        kept = f"files/{project}/{id}"
        if data is not None and not reason:
            store.write_once(kept, data)
        done = _finish(project, id, kept, reason)
        if done != "clean":
            store.delete(kept)  # An earlier try may have kept it before it was stopped.
    elif file and file.status == "waiting":
        return
    store.delete(_waiting(UUID(job.input["upload"])))


def _place(job: Job) -> tuple[UUID, UUID]:
    if not job.project_id:
        raise jobs.CannotFinish("This job names no project.")
    return job.project_id, UUID(job.input["file"])


def _reason(file: File, data: bytes | None) -> str | None:
    """Why this file is refused, or None if it may be kept. Raises if the check itself failed."""
    if data is None:
        return f"The file did not arrive. {SEND_AGAIN}"
    if len(data) != file.size or sha256(data).digest() != file.sha256:
        return f"What arrived is not the file that was chosen. {SEND_AGAIN}"
    found = check_file(data, FIELD_TYPES[file.media_type])
    if found == "wrong_type" and file.kind == "field":
        return WRONG_MEDIA
    return REASONS[found] if found else None


def _finish(project: UUID, id: UUID, kept: str, reason: str | None) -> str | None:
    """Saves the answer, unless one was saved already. Returns the status it has now."""
    with transaction(project=project) as db:
        file = _find(db, project, id, lock=True)
        if not file:
            return None
        if file.status == "scanning":
            if reason:
                _refuse(db, file, reason)
            else:
                file.status, file.storage_key = "clean", kept
                write_down(
                    db,
                    "file.accepted",
                    actor=None,
                    kind="system",
                    project=project,
                    target=("file", id),
                )
        return file.status


def _refuse(db: Session, file: File, reason: str) -> None:
    file.status, file.reject_reason = "rejected", reason
    write_down(
        db,
        "file.refused",
        actor=None,
        kind="system",
        project=file.project_id,
        target=("file", file.id),
    )


@jobs.handles("file_tidy")
def _tidy(job: Job) -> None:
    """Ends uploads that nobody finished, and empties their place in the waiting area.

    Row security hides files until a project is named, so a sweep cannot search for them.
    Each upload has its own job instead, which the hourly sweep sends when its time has come.
    """
    project, id = _place(job)
    upload, now = UUID(job.input["upload"]), datetime.now(UTC)
    with transaction(project=project) as db:
        file = _find(db, project, id, lock=True)
        if file and file.status == "waiting":
            if now - file.updated_at < ABANDONED:  # A new link was given since.
                return _tidy_later(db, project, id, upload)
            _refuse(db, file, f"The file did not arrive in time. {SEND_AGAIN}")
        elif file and file.status == "scanning":
            if now - file.updated_at < GIVE_UP:
                _start_check(db, project, file)
                return _tidy_later(db, project, id, upload)
            _refuse(db, file, f"We could not check this file. {SEND_AGAIN}")
    store.delete(_waiting(upload))
