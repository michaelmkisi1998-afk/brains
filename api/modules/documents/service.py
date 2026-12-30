"""Documents: reading an upload into sections, editing them, and saved versions.

A section is a heading and what stands under it, up to the next heading. Its draft is saved while
the researcher types. A version is a copy that never changes, so anything can be brought back.
"""

import json
import logging
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any
from uuid import UUID

from pydantic import TypeAdapter, ValidationError
from sqlalchemy import Text, cast, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from core import files, jobs, switches
from core.activity import write_down
from core.database import new_id, transaction
from core.models import Job
from core.problems import Problem, not_found
from core.queue import count
from core.repeats import once
from core.sandbox import SandboxError
from modules.documents.edits import Edit as Edit
from modules.documents.edits import apply_edits as apply_edits
from modules.documents.edits import numbered as numbered
from modules.documents.edits import reword as reword
from modules.documents.importer import CannotRead as CannotRead
from modules.documents.importer import read
from modules.documents.models import (
    Document,
    DocumentVersion,
    DocumentVersionSection,
    Section,
    SectionVersion,
)
from modules.documents.schemas import (
    Contents,
    DocumentContent,
    Figure,
    Heading,
    Paragraph,
    Run,
    SavedBlock,
    SavedFigure,
    Table,
)
from modules.documents.section_schemas import (
    DocumentChanges,
    Move,
    NewDocument,
    NewSection,
    SectionText,
    Split,
)

log = logging.getLogger(__name__)

MOST_SECTIONS = 2000
MOST_SECTION = 900_000
"""Letters of saved text and layout. A request may hold 1 MB, so more could not be edited."""
MOST_DOCUMENT = 20_000_000
NEW_A_DAY = 100
READS_A_DAY = 200
VERSIONS_A_DAY = 500
"""For each person, because anyone can make many projects."""
NOT_READ = "BRAINS could not read this file just now. Try again."

_blocks = TypeAdapter[list[SavedBlock]](list[SavedBlock])


# Opening


def _find(db: Session, project: UUID, id: UUID, *, lock: bool = False) -> Document:
    query = select(Document).where(Document.project_id == project, Document.id == id)
    if document := db.scalar(query.with_for_update() if lock else query):
        return document
    raise not_found()


def every(db: Session, project: UUID) -> list[Document]:
    query = select(Document).where(Document.project_id == project)
    return list(db.scalars(query.order_by(Document.created_at.desc(), Document.id.desc())))


def show(db: Session, project: UUID, id: UUID) -> Document:
    document = _find(db, project, id)
    if document.parse_status == "queued" and not jobs.look(db, _reading(id)):
        # Its worker was stopped too often to finish. It may have finished a moment ago, too.
        document = _find(db, project, id, lock=True)
        db.refresh(document)
        if document.parse_status == "queued":
            document.parse_status, document.parse_error = "failed", NOT_READ
            db.flush()
            db.refresh(document)
    return document


def sections(db: Session, project: UUID, document: UUID) -> list[Section]:
    query = select(Section).where(Section.project_id == project, Section.document_id == document)
    query = query.where(Section.removed_at.is_(None))
    return list(db.scalars(query.order_by(Section.position, Section.id)))


def find_sections(db: Session, project: UUID, ids: Iterable[UUID]) -> dict[UUID, Section]:
    """In any document of this project. One that was removed is left out."""
    query = select(Section).where(Section.project_id == project, Section.id.in_(list(ids)))
    return {s.id: s for s in db.scalars(query.where(Section.removed_at.is_(None)))}


def section(db: Session, project: UUID, document: UUID, id: UUID) -> Section:
    query = select(Section).where(Section.project_id == project, Section.document_id == document)
    if found := db.scalar(query.where(Section.id == id, Section.removed_at.is_(None))):
        return found
    raise not_found()


# Starting


def _reading(id: UUID) -> str:
    return f"document_read:{id}"


def _limit(name: str, user: UUID, most: int) -> None:
    if count(f"{name}:{user}", 86400) > most:
        raise Problem(
            429,
            "too_many_today",
            "That is too many for one day",
            "This limit keeps BRAINS quick for everyone.",
            "Try again tomorrow.",
            wait=86400,
        )


def make(
    db: Session, project: UUID, user: UUID, body: NewDocument, key: str | None = None
) -> Document:
    """Safe to repeat: with the same key, or for an upload, as one file leads to one document."""
    if not body.file_id:
        id = new_id()
        if first := once(db, user, f"documents.make:{project}", key, body, id):
            return _find(db, project, first)
        _limit("documents", user, NEW_A_DAY)
        document = _new(project, user, body, origin="created")
        document.id = id
        db.add(document)
        db.flush()
        _save(db, document, user, "Started", "researcher")
    else:
        file = files.get(db, project, body.file_id)
        if file.kind != "original" or file.status != "clean":
            raise Problem(409, "file_not_ready", "This file is not ready to be read")
        row = {"id": new_id(), "project_id": project, "created_by": user, "kind": body.kind}
        row |= {"title": body.title, "source_file_id": file.id, "origin": "uploaded"}
        db.execute(insert(Document).values(**row, parse_status="queued").on_conflict_do_nothing())
        query = select(Document).where(Document.project_id == project)
        document = db.scalars(
            query.where(Document.source_file_id == file.id).with_for_update()
        ).one()
        if document.id != row["id"]:
            if document.parse_status != "failed":
                return document
            document.parse_status, document.parse_error = "queued", None
        switches.need(db, "imports")
        _limit("reads", user, READS_A_DAY)
        data = {"document": str(document.id)}
        name = _reading(document.id)
        jobs.start(db, "document_read", data, user=user, project=project, dedupe=name)
    write_down(db, "document.made", actor=user, project=project, target=("document", document.id))
    db.flush()
    db.refresh(document)
    return document


def change(
    db: Session, project: UUID, user: UUID, document: UUID, body: DocumentChanges
) -> Document:
    found = _find(db, project, document, lock=True)
    found.title, found.kind = body.title or found.title, body.kind or found.kind
    write_down(db, "document.changed", actor=user, project=project, target=("document", document))
    db.flush()
    db.refresh(found)
    return found


def _new(project: UUID, user: UUID, body: NewDocument, origin: str) -> Document:
    return Document(
        id=new_id(),
        project_id=project,
        created_by=user,
        kind=body.kind,
        title=body.title,
        origin=origin,
    )


@jobs.handles("document_read", "slow")
def _read(job: Job) -> None:
    """Safe to run twice: pictures keep their IDs, and the sections are saved only once."""
    if not job.project_id:
        raise jobs.CannotFinish("This job names no project.")
    project, id = job.project_id, UUID(job.input["document"])
    with transaction(project=project) as db:
        document = _find(db, project, id)
        if document.parse_status != "queued" or not document.source_file_id:
            return
        file = files.get(db, project, document.source_file_id)
    data = files.read_kept(file)
    try:
        content = read(data, files.TYPES[file.media_type])
    except CannotRead as error:
        log.warning("Document %s cannot be read: %s at %s", id, error.reason, error.where)
        return _fail(project, id, str(error))
    except SandboxError:
        if job.attempts >= job.max_attempts:
            _fail(project, id, NOT_READ)
        raise
    headings = sum(isinstance(b, Heading) for part in content.sections for b in part.blocks)
    if headings >= MOST_SECTIONS:
        return _fail(project, id, "This file has too many headings. Split it into smaller files.")
    pictures = {
        sha256(block.image).digest(): files.keep_picture(project, block.image)
        for part in content.sections
        for block in part.blocks
        if isinstance(block, Figure)
    }
    with transaction(project=project) as db:
        document = _find(db, project, id, lock=True)
        if document.parse_status != "queued":
            return
        _fill(db, document, content, pictures)
        document.parse_status, document.pages = "parsed", content.pages
        document.used_ocr = content.used_ocr
        document.parse_warnings = {"lost": content.lost, "notes": content.warnings}
        db.flush()
        _save(db, document, document.created_by, "As uploaded", "import")
        write_down(
            db,
            "document.read",
            actor=None,
            kind="system",
            project=project,
            target=("document", id),
        )


def pages_of(data: bytes) -> list[tuple[int | None, str]]:
    """The words of a PDF that is no document of the project, such as a source, page by page."""
    out: list[tuple[int | None, str]] = []
    for part in read(data, "pdf").sections:
        for block in part.blocks:
            text = block.text if isinstance(block, Heading) else _words_of(block)
            page = block.page or (out[-1][0] if out else None)
            if out and out[-1][0] == page:
                out[-1] = (page, f"{out[-1][1]}\n{text}")
            else:
                out.append((page, text))
    return out


def _words_of(block: Paragraph | Table | Figure | Contents) -> str:
    if isinstance(block, Figure):
        return block.caption or ""
    return words([block])


def _fail(project: UUID, id: UUID, why: str) -> None:
    with transaction(project=project) as db:
        document = _find(db, project, id, lock=True)
        if document.parse_status == "queued":
            document.parse_status, document.parse_error = "failed", why


def _fill(
    db: Session, document: Document, content: DocumentContent, pictures: dict[bytes, UUID]
) -> None:
    """Each heading starts a section. Words before the first heading get one with no heading."""
    made: list[tuple[Section, list[SavedBlock]]] = []

    def start(heading: Heading | None, part: str) -> None:
        row = Section(
            id=new_id(),
            project_id=document.project_id,
            document_id=document.id,
            created_by=document.created_by,
            heading=heading.text[:500] if heading else "",
            level=heading.level if heading else 1,
            part=part,
            position=len(made),
            source_page=heading.page if heading else 1,
            unsure=heading.unsure if heading else False,
        )
        made.append((row, []))
        if heading and len(heading.text) > 500:  # Not a heading, but nothing may be lost.
            made[-1][1].append(Paragraph(runs=[Run(text=heading.text)], page=heading.page))

    for part in content.sections:
        for block in part.blocks:
            if isinstance(block, Heading):
                start(block, part.part)
                continue
            if not made:
                start(None, part.part)
            saved: SavedBlock
            if isinstance(block, Figure):
                saved = SavedFigure(
                    caption=block.caption,
                    picture=pictures[sha256(block.image).digest()],
                    width_cm=min(block.width_cm, 100),
                    page=block.page,
                )
            else:
                saved = block
            made[-1][1].append(saved.model_copy(update={"sideways": part.sideways}))
    for row, blocks in made:
        _write(row, blocks)
        db.add(row)
    db.flush()


# Editing


def words(blocks: Sequence[SavedBlock]) -> str:
    """The plain text of these blocks, one line for each."""
    lines: list[str] = []
    for block in blocks:
        if isinstance(block, Paragraph):
            mark = f"{block.marker} " if block.marker else ""
            lines.append(mark + "".join(r.text for r in block.runs))
        elif isinstance(block, Table):
            lines.append(block.caption or "")
            lines += ["\t".join(c.text for c in row) for row in block.rows]
        elif isinstance(block, SavedFigure):
            lines.append(block.caption or "")
    return "\n".join(line for line in lines if line)


def blocks_of(content: list[Any]) -> list[SavedBlock]:
    return _blocks.validate_python(content)


def _write(row: Section, blocks: Sequence[SavedBlock]) -> None:
    row.draft_content = [b.model_dump(mode="json", exclude_defaults=False) for b in blocks]
    row.draft_text = words(blocks)


def hold(db: Session, project: UUID, ids: Iterable[UUID]) -> None:
    """Nobody else can change these sections until the transaction ends. Every change to a section
    first takes its document, so taking that is enough."""
    inside = select(Section.document_id).where(Section.project_id == project, Section.id.in_(ids))
    held = select(Document.id).where(Document.project_id == project, Document.id.in_(inside))
    db.execute(held.order_by(Document.id).with_for_update())


def _open(db: Session, project: UUID, document: UUID) -> Document:
    """For a change to the order or number of sections. One at a time for each document."""
    found = _find(db, project, document, lock=True)
    if found.parse_status in ("queued", "failed"):
        raise Problem(409, "not_read_yet", "This document has not been read yet")
    return found


def _changed() -> Problem:
    return Problem(
        412,
        "changed_elsewhere",
        "This section was changed somewhere else",
        "Your text was not saved, so that it does not replace the other change.",
        "Compare the two, then save again.",
    )


def _same(row: Section, version: int) -> None:
    if row.row_version != version:
        raise _changed()


def write(
    db: Session, project: UUID, document: UUID, id: UUID, body: SectionText, version: int
) -> Section:
    """Saves the draft, unless someone saved another one since `version` was read."""
    # Waits for a join, a split or an old version coming back, which read text and then move it.
    _open(db, project, document)
    found = section(db, project, document, id)
    _own_pictures(db, project, body.blocks)
    if not body.heading and found.heading:
        raise Problem(422, "not_valid", "A section needs a heading")
    row = Section()
    _write(row, body.blocks)
    others = select(func.sum(func.length(cast(Section.draft_content, Text))))
    others = others.where(Section.project_id == project, Section.document_id == document)
    total = db.scalar(others.where(Section.id != id, Section.removed_at.is_(None))) or 0
    if total + len(json.dumps(row.draft_content, ensure_ascii=False)) > MOST_DOCUMENT:
        raise Problem(
            409,
            "document_too_long",
            "This document has become too long",
            "Your last words were not saved.",
            "Move some of it to a new document.",
        )
    done = db.execute(
        update(Section)
        .where(Section.project_id == project, Section.id == id, Section.removed_at.is_(None))
        .where(Section.row_version == version)
        .values(
            heading=body.heading,
            level=body.level,
            draft_content=row.draft_content,
            draft_text=row.draft_text,
            unsure=False if body.heading != found.heading else Section.unsure,
        )
        .returning(Section.id)
    )
    if done.scalar() is None:
        raise _changed()
    db.refresh(found)
    return found


def section_version(db: Session, project: UUID, id: UUID) -> SectionVersion:
    query = select(SectionVersion).where(SectionVersion.project_id == project)
    if found := db.scalar(query.where(SectionVersion.id == id)):
        return found
    raise not_found()


def _own_pictures(db: Session, project: UUID, blocks: Sequence[SavedBlock]) -> None:
    wanted = {b.picture for b in blocks if isinstance(b, SavedFigure)}
    if wanted - files.pictures(db, project, wanted):
        raise Problem(422, "unknown_picture", "A picture in this text is not in this project")


def checked(db: Session, project: UUID, raw: dict[str, Any]) -> SectionText:
    """The researcher's own wording of a solution, before it is kept."""
    try:
        body = SectionText.model_validate(raw)
    except ValidationError as error:
        raise Problem(422, "not_valid", "This text cannot be saved") from error
    _own_pictures(db, project, body.blocks)
    if len(json.dumps([b.model_dump(mode="json") for b in body.blocks])) > MOST_SECTION:
        raise Problem(409, "section_too_long", "This section would be too long to edit")
    return body


def rewrite(db: Session, row: Section, body: SectionText) -> None:
    """For an approved solution. Its document is already held still, and a version is saved."""
    row.heading, row.level = body.heading, body.level
    _write(row, body.blocks)


def looks_right(db: Session, project: UUID, document: UUID, id: UUID, version: int) -> Section:
    """The researcher says that BRAINS was right about this heading."""
    _open(db, project, document)
    row = section(db, project, document, id)
    _same(row, version)
    row.unsure = False
    db.flush()
    db.refresh(row)
    return row


def _place(db: Session, rows: list[Section]) -> None:
    for n, row in enumerate(rows):
        if row.position != n:
            row.position = n
    db.flush()


def _index(rows: list[Section], id: UUID | None) -> int:
    """Where the section after this one belongs. 0 if there is none before it."""
    if id is None:
        return 0
    for n, row in enumerate(rows):
        if row.id == id:
            return n + 1
    raise not_found()


def _room(rows: list[Section]) -> None:
    if len(rows) >= MOST_SECTIONS:
        raise Problem(409, "too_many_sections", "This document has too many sections")


def add(
    db: Session,
    project: UUID,
    user: UUID,
    document: UUID,
    body: NewSection,
    key: str | None = None,
) -> Section:
    _open(db, project, document)
    id = new_id()
    if first := once(db, user, f"sections.add:{document}", key, body, id):
        return section(db, project, document, first)
    rows = sections(db, project, document)
    _room(rows)
    at = _index(rows, body.after)
    near = rows[at - 1] if at else rows[0] if rows else None
    row = Section(id=id, project_id=project, document_id=document, created_by=user)
    row.heading, row.level = body.heading, body.level
    row.part, row.position = near.part if near else "body", at
    db.add(row)
    rows.insert(at, row)
    _place(db, rows)
    db.refresh(row)
    return row


def move(
    db: Session, project: UUID, document: UUID, id: UUID, body: Move, version: int
) -> list[Section]:
    _open(db, project, document)
    row = section(db, project, document, id)
    _same(row, version)
    if body.after == id:
        raise not_found()
    rows = [r for r in sections(db, project, document) if r.id != id]
    rows.insert(_index(rows, body.after), row)
    _place(db, rows)
    return _again(db, rows)


def _again(db: Session, rows: list[Section]) -> list[Section]:
    for row in rows:
        db.refresh(row)
    return rows


def split(
    db: Session, project: UUID, user: UUID, document: UUID, id: UUID, body: Split, version: int
) -> list[Section]:
    """A paragraph becomes a heading, and what follows it moves under that heading."""
    _open(db, project, document)
    rows = sections(db, project, document)
    _room(rows)
    row = section(db, project, document, id)
    _same(row, version)
    blocks = blocks_of(row.draft_content)
    chosen = blocks[body.at] if body.at < len(blocks) else None
    text = words([chosen]).strip() if isinstance(chosen, Paragraph) else ""
    if not chosen or not text or len(text) > 500:
        raise Problem(422, "not_a_heading", "Only a short paragraph can become a heading")
    new = Section(id=new_id(), project_id=project, document_id=document, created_by=user)
    new.heading, new.level, new.part = text, body.level, row.part
    new.position, new.source_page = 0, chosen.page
    _write(new, blocks[body.at + 1 :])
    _write(row, blocks[: body.at])
    db.add(new)
    rows.insert(_index(rows, id), new)
    _place(db, rows)
    return _again(db, rows)


def join(db: Session, project: UUID, document: UUID, id: UUID, version: int) -> list[Section]:
    """This was never a heading. It becomes a paragraph at the end of the section before it."""
    _open(db, project, document)
    rows = sections(db, project, document)
    row = section(db, project, document, id)
    _same(row, version)
    at = _index(rows, id) - 1
    if at == 0:
        raise Problem(409, "first_section", "There is no section before this one to join")
    before = rows[at - 1]
    line = [Paragraph(runs=[Run(text=row.heading)], page=row.source_page)] if row.heading else []
    _write(before, [*blocks_of(before.draft_content), *line, *blocks_of(row.draft_content)])
    if len(json.dumps(before.draft_content, ensure_ascii=False)) > MOST_SECTION:
        raise Problem(
            409, "section_too_long", "Together, these two sections would be too long to edit"
        )
    row.removed_at = datetime.now(UTC)
    rows.remove(row)
    _place(db, rows)
    return _again(db, rows)


def remove(
    db: Session, project: UUID, user: UUID, document: UUID, id: UUID, version: int
) -> list[Section]:
    """Saves a version first, so that the text can always be brought back."""
    found = _open(db, project, document)
    row = section(db, project, document, id)
    _same(row, version)
    _save(db, found, user, "Before a section was removed", "researcher")
    row.removed_at = datetime.now(UTC)
    rows = [r for r in sections(db, project, document) if r.id != id]
    _place(db, rows)
    return _again(db, rows)


def confirm(db: Session, project: UUID, user: UUID, document: UUID) -> Document:
    """The researcher has looked at what was read, and corrected it."""
    found = _open(db, project, document)
    if not found.confirmed_at:
        found.confirmed_at = datetime.now(UTC)
        _save(db, found, user, "Checked after the upload", "researcher")
        write_down(
            db, "document.confirmed", actor=user, project=project, target=("document", document)
        )
        db.flush()
        db.refresh(found)
    return found


# Versions


def _digest(row: Section | SectionVersion, content: list[Any]) -> bytes:
    whole = [row.heading, row.level, row.part, content]
    return sha256(json.dumps(whole, sort_keys=True).encode()).digest()


def _save(
    db: Session,
    document: Document,
    user: UUID | None,
    label: str | None,
    author: str,
    *,
    authors: Mapping[UUID, str] | None = None,
    proposal: UUID | None = None,
) -> DocumentVersion:
    """Copies the sections that changed since they were last saved. The rest are shared.

    `authors` names the author of single sections, and `proposal` the solution they came from.
    """
    authors = authors or {}
    if user and author == "researcher":
        _limit("versions", user, VERSIONS_A_DAY)
    project = document.project_id
    rows = sections(db, project, document.id)
    last = select(func.max(DocumentVersion.number)).where(
        DocumentVersion.project_id == project, DocumentVersion.document_id == document.id
    )
    version = DocumentVersion(
        id=new_id(),
        project_id=project,
        document_id=document.id,
        number=(db.scalar(last) or 0) + 1,
        label=label or None,
        proposal_id=proposal,
        created_by=user,
    )
    db.add(version)
    db.flush()
    ids = [r.id for r in rows]
    newest = select(SectionVersion.section_id, func.max(SectionVersion.number).label("number"))
    newest = newest.where(SectionVersion.project_id == project, SectionVersion.section_id.in_(ids))
    numbers = {
        row.section_id: row.number for row in db.execute(newest.group_by(SectionVersion.section_id))
    }
    current = [r.current_version_id for r in rows if r.current_version_id]
    saved = select(SectionVersion).where(SectionVersion.project_id == project)
    kept = {v.id: v.content_sha256 for v in db.scalars(saved.where(SectionVersion.id.in_(current)))}
    for row in rows:
        digest = _digest(row, row.draft_content)
        if not row.current_version_id or kept.get(row.current_version_id) != digest:
            copy = SectionVersion(
                id=new_id(),
                project_id=project,
                section_id=row.id,
                number=numbers.get(row.id, 0) + 1,
                heading=row.heading,
                level=row.level,
                part=row.part,
                content=row.draft_content,
                content_text=row.draft_text,
                content_sha256=digest,
                author_kind=authors.get(row.id, author),
                proposal_id=proposal if row.id in authors else None,
                created_by=user,
            )
            db.add(copy)
            row.current_version_id = copy.id
    db.flush()
    for n, row in enumerate(rows):
        db.add(
            DocumentVersionSection(
                id=new_id(),
                project_id=project,
                document_version_id=version.id,
                section_version_id=row.current_version_id,
                position=n,
            )
        )
    db.flush()
    db.refresh(version)
    return version


def _unchanged(db: Session, project: UUID, document: UUID) -> DocumentVersion | None:
    """The newest version, if the text is still exactly that."""
    for newest in versions(db, project, document)[:1]:
        inside = version(db, project, document, newest.id)[1]
        rows = sections(db, project, document)
        if [v.section_id for v in inside] == [r.id for r in rows] and all(
            v.content_sha256 == _digest(r, r.draft_content)
            for v, r in zip(inside, rows, strict=True)
        ):
            return newest
    return None


def save(
    db: Session, project: UUID, user: UUID, document: UUID, label: str | None
) -> DocumentVersion:
    found, newest = _open(db, project, document), _unchanged(db, project, document)
    if newest and label in (None, newest.label):
        return newest
    version = _save(db, found, user, label, "researcher")
    target = ("document_version", version.id)
    write_down(db, "document.saved", actor=user, project=project, target=target)
    return version


def snapshot(
    db: Session, project: UUID, user: UUID, document: UUID, label: str
) -> tuple[DocumentVersion, Document]:
    """A saved version of the text as it is now. The newest one, if nothing changed since."""
    found = _open(db, project, document)
    if newest := _unchanged(db, project, document):
        return newest, found
    return save(db, project, user, document, label), found


def save_solution(
    db: Session,
    project: UUID,
    user: UUID,
    document: UUID,
    proposal: UUID,
    authors: Mapping[UUID, str],
) -> None:
    found = _open(db, project, document)
    label = "A solution was applied"
    _save(db, found, user, label, "researcher", authors=authors, proposal=proposal)


def current(db: Session, project: UUID, document: UUID) -> DocumentVersion | None:
    """The newest saved version, only while the text is still the same as in it."""
    _find(db, project, document)
    return _unchanged(db, project, document)


def versions(db: Session, project: UUID, document: UUID) -> list[DocumentVersion]:
    _find(db, project, document)
    query = select(DocumentVersion).where(DocumentVersion.project_id == project)
    query = query.where(DocumentVersion.document_id == document)
    return list(db.scalars(query.order_by(DocumentVersion.number.desc())))


def version(
    db: Session, project: UUID, document: UUID, id: UUID
) -> tuple[DocumentVersion, list[SectionVersion]]:
    query = select(DocumentVersion).where(DocumentVersion.project_id == project)
    found = db.scalar(
        query.where(DocumentVersion.document_id == document, DocumentVersion.id == id)
    )
    if not found:
        raise not_found()
    inside = (
        select(SectionVersion)
        .join(
            DocumentVersionSection,
            (DocumentVersionSection.project_id == SectionVersion.project_id)
            & (DocumentVersionSection.section_version_id == SectionVersion.id),
        )
        .where(SectionVersion.project_id == project)
        .where(DocumentVersionSection.document_version_id == id)
        .order_by(DocumentVersionSection.position)
    )
    return found, list(db.scalars(inside))


def bring_back(db: Session, project: UUID, user: UUID, document: UUID, id: UUID) -> DocumentVersion:
    """Today's text is saved first, so that going back can itself be undone."""
    found = _open(db, project, document)
    old, inside = version(db, project, document, id)
    _save(db, found, user, f"Before version {old.number} was brought back", "researcher")
    now = datetime.now(UTC)
    query = select(Section).where(Section.project_id == project, Section.document_id == document)
    rows = {r.id: r for r in db.scalars(query)}
    kept = {v.section_id for v in inside}
    for row in rows.values():
        if row.id not in kept and not row.removed_at:
            row.removed_at = now
    for n, saved in enumerate(inside):
        row = rows[saved.section_id]
        row.heading, row.level, row.part = saved.heading, saved.level, saved.part
        row.draft_content, row.draft_text = saved.content, saved.content_text
        row.position, row.removed_at, row.current_version_id = n, None, saved.id
    db.flush()
    made = _save(db, found, user, f"Version {old.number} brought back", "researcher")
    target = ("document_version", old.id)
    write_down(db, "document.brought_back", actor=user, project=project, target=target)
    return made
