"""Photos, sound and files of a record. The record comes first and names them by their checksum.

needed:   not here yet, so the phone asks for a link, sends the file and confirms it
checking: a job compares the checksum and looks for viruses
arrived:  a permanent copy is kept
refused:  the file itself is bad. It is not kept, so the phone may hold the only one
"""

from collections.abc import Iterable
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from core import files
from core.models import File
from core.problems import Problem
from core.sandbox import MediaType
from core.security import fingerprint
from core.store import Link
from modules.fieldwork.models import Media, Record
from modules.fieldwork.phones import OnPhone
from modules.fieldwork.sync_schemas import (
    AskUpload,
    MediaAnswer,
    MediaName,
    MediaStanding,
    Upload,
)
from modules.instruments import service as instruments
from modules.projects import service as projects

PICTURES: tuple[MediaType, ...] = ("jpeg", "png", "webp", "heic")
SOUNDS: tuple[MediaType, ...] = ("m4a", "3gp", "mp3", "wav", "ogg", "amr")
FITS: dict[str, tuple[files.FieldType, ...]] = {
    "image": PICTURES,
    "audio": SOUNDS,
    "file": ("docx", "pdf", *PICTURES, *SOUNDS),
}


def mark_of(sha: str) -> bytes:
    """What is kept of a record's checksum. With our key, because a plain checksum of a text with
    a phone number in it lets someone with a stolen copy of the database try every number."""
    return bytes.fromhex(fingerprint(f"record:{sha}"))


def rows_of(db: Session, project: UUID, ids: Iterable[UUID]) -> dict[tuple[UUID, bytes], UUID]:
    """The row that holds each copy, by the ID that the phone gave and mark_of(checksum)."""
    query = select(Record.id, Record.copy_of, Record.sent_mark)
    query = query.where(Record.project_id == project)
    ids = list(ids)
    rows = db.execute(query.where(or_(Record.id.in_(ids), Record.copy_of.in_(ids))))
    return {(r.copy_of or r.id, r.sent_mark): r.id for r in rows}


def state_of(file: File | None) -> tuple[str, str | None]:
    """With the reason, if it was refused or did not arrive."""
    if not file or file.status == "waiting":
        return "needed", None
    if file.status == "rejected":
        return ("refused" if files.refused_for_good(file) else "needed"), file.reject_reason
    return ("checking" if file.status == "scanning" else "arrived"), None


def standing(db: Session, project: UUID, rows: Iterable[UUID]) -> dict[UUID, list[MediaStanding]]:
    out: dict[UUID, list[MediaStanding]] = {row: [] for row in rows}
    found = with_files(db, project, out)
    asked = instruments.questions(db, project, {m.question_id for m, _ in found})
    for one, file in found:
        out[one.submission_id].append(_standing(one, file, asked[one.question_id].key))
    return out


def with_files(db: Session, project: UUID, rows: Iterable[UUID]) -> list[tuple[Media, File | None]]:
    query = select(Media, File).outerjoin(
        File, (File.project_id == Media.project_id) & (File.id == Media.file_id)
    )
    query = query.where(Media.project_id == project, Media.submission_id.in_(list(rows)))
    return [(m, f) for m, f in db.execute(query.order_by(Media.id))]


def _standing(one: Media, file: File | None, key: str) -> MediaStanding:
    state, reason = state_of(file)
    return MediaStanding(
        question_key=key,
        sha256=one.sha256.hex(),
        state=state,  # pyright: ignore[reportArgumentType]
        reason=reason,
    )


def all_there(items: Iterable[MediaStanding]) -> bool:
    return all(m.state == "arrived" for m in items)


def _find(db: Session, phone: OnPhone, body: MediaName) -> tuple[Media, instruments.Asked]:
    """Locked, so that a request that is sent twice does not make two files."""
    row = rows_of(db, phone.project, [body.record_id]).get(
        (body.record_id, mark_of(body.record_sha256))
    )
    if row:
        query = select(Media).where(Media.project_id == phone.project, Media.submission_id == row)
        query = query.where(Media.sha256 == bytes.fromhex(body.sha256)).order_by(Media.id)
        found = db.scalars(query.with_for_update(key_share=True)).all()
        asked = instruments.questions(db, phone.project, {m.question_id for m in found})
        for one in found:
            if asked[one.question_id].key == body.question_key:
                return one, asked[one.question_id]
    raise Problem(
        *(404, "media_unknown", "No saved record names this file"),
        action="Send the record first.",
    )


def ask(db: Session, phone: OnPhone, body: AskUpload) -> MediaAnswer:
    one, question = _find(db, phone, body)
    if body.type not in FITS[question.type]:
        raise Problem(422, "wrong_type", "This type of file does not fit the question")
    file, link = files.ask_field(
        *(db, phone.project, phone.operator.user_id, one.file_id),
        *(body.type, body.bytes, one.sha256),
        owner=projects.owner_of(db, phone.project),
        sensitive=question.identifying,
    )
    if one.file_id != file.id:
        one.file_id = file.id
        db.flush()
    return _answer(db, phone, one, file, question.key, link)


def confirm(db: Session, phone: OnPhone, body: MediaName) -> MediaAnswer:
    """Starts the check. What the phone says is not believed before that."""
    one, question = _find(db, phone, body)
    file = None
    if one.file_id:
        user = phone.operator.user_id
        file = files.complete_field(db, phone.project, user, one.file_id)
    return _answer(db, phone, one, file, question.key, None)


def _answer(
    db: Session, phone: OnPhone, one: Media, file: File | None, key: str, link: Link | None
) -> MediaAnswer:
    every = standing(db, phone.project, [one.submission_id])[one.submission_id]
    return MediaAnswer(
        **_standing(one, file, key).model_dump(),
        upload=Upload(url=link.url, expires_at=link.expires_at) if link else None,
        complete=all_there(every),
    )
