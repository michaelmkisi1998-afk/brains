"""Exports: a saved document as Word and PDF, checked against the page rules.

preparing: a job builds both files in the sandbox and measures the PDF
ready:     both can be downloaded, with a list of the page rules that pass or fail
failed:    nothing was made, and the reason is kept
"""

from collections.abc import Collection, Mapping, Sequence
from hashlib import sha256
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core import files, jobs, switches
from core.activity import write_down
from core.database import new_id, transaction
from core.models import Job
from core.problems import Problem, not_found
from core.queue import count
from core.sandbox import FileType, measure_pdf
from core.store import Link
from modules.documents import service as documents
from modules.documents.schemas import (
    Block,
    Contents,
    DocumentContent,
    Figure,
    Heading,
    Paragraph,
    SavedBlock,
    SavedFigure,
    Section,
    Table,
)
from modules.exports.checks import Measured, check_length, check_pages, count_words
from modules.exports.models import Artifact, Package
from modules.exports.render import export
from modules.exports.schemas import ExportShown
from modules.references import service as references
from modules.rule_pack import service as rule_pack
from modules.rule_pack.schemas import FormatRules, Kind

MOST_A_DAY = 50
"""For each person, because each one keeps the sandbox busy for up to a minute."""
MOST_WAITING = 3
"""For each person, so that nobody fills the queue that everyone shares."""
MOST_SHOWN = 50
MOST_BLOCKS = 20_000
MOST_LISTED = 5_000
"""Lines in all the contents lists together. Each list repeats every heading or caption."""
MOST_LETTERS = 5_000_000
MOST_PICTURES = 80 * 1024 * 1024
PICTURES_TOO_LARGE = "The pictures in this document are too large. Use smaller ones."
NOT_MADE = "BRAINS could not make these files just now. Try again."
JOBS = ("document_export", "response_table", "record_export")
OF_A_DOCUMENT = ("document", "response_table")
LIMITS = ("most_pages", "least_pages", "most_words", "abstract_words")


def making(id: UUID) -> str:
    return f"export:{id}"


def may_start(db: Session, user: UUID) -> None:
    unfinished = select(func.count()).select_from(Job).where(Job.user_id == user)
    unfinished = unfinished.where(Job.kind.in_(JOBS))
    unfinished = unfinished.where(Job.status.in_(("queued", "running")))
    if (db.scalar(unfinished) or 0) >= MOST_WAITING:
        raise Problem(
            429,
            "exports_waiting",
            "Your other exports are not finished yet",
            f"BRAINS makes {MOST_WAITING} at a time for each person.",
            "Wait for one of them, then try again.",
            wait=60,
        )
    if count(f"exports:{user}", 86400) > MOST_A_DAY:
        raise Problem(
            429,
            "too_many_exports",
            "Too many exports today",
            f"You can make {MOST_A_DAY} a day.",
            "Try again tomorrow.",
            wait=86400,
        )


def make(db: Session, project: UUID, user: UUID, document: UUID) -> Package:
    """Saves the document as it is now, and makes the files from that saved version."""
    switches.need(db, "exports")
    version, found = documents.snapshot(db, project, user, document, "Before an export")
    waiting = select(Package).where(
        Package.project_id == project,
        Package.kind == "document",
        Package.document_version_id == version.id,
        Package.status == "preparing",
    )
    if same := db.scalar(waiting):
        return same
    may_start(db, user)
    kind: Kind = "proposal" if found.kind == "proposal" else "dissertation"
    rules = rule_pack.show(db, project, kind).rules
    # A page limit for a dissertation says nothing about one chapter or a journal article.
    whole = found.kind in ("proposal", "dissertation")
    package = Package(
        id=new_id(),
        project_id=project,
        kind="document",
        document_version_id=version.id,
        created_by=user,
        options={
            "document": str(document),
            "title": found.title,
            "number": version.number,
            "format": {r.key: r.value for r in rules if r.category == "format"},
            "limits": {r.key: r.value for r in rules if whole and r.key in LIMITS},
        },
    )
    db.add(package)
    db.flush()
    db.refresh(package)
    data = {"export": str(package.id)}
    jobs.start(db, "document_export", data, user=user, project=project, dedupe=making(package.id))
    write_down(db, "export.asked", actor=user, project=project, target=("export", package.id))
    return package


def find(
    db: Session,
    project: UUID,
    id: UUID,
    kinds: Collection[str] = OF_A_DOCUMENT,
    *,
    lock: bool = False,
) -> Package:
    query = select(Package).where(Package.project_id == project, Package.id == id)
    query = query.where(Package.kind.in_(kinds))
    if package := db.scalar(query.with_for_update() if lock else query):
        return package
    raise not_found()


def show(db: Session, project: UUID, id: UUID, kinds: Collection[str] = OF_A_DOCUMENT) -> Package:
    package = find(db, project, id, kinds)
    if package.status == "preparing" and not jobs.look(db, making(id)):
        # Its worker was stopped too often to finish. It may have finished a moment ago, too.
        package = find(db, project, id, kinds, lock=True)
        db.refresh(package)
        if package.status == "preparing":
            package.status, package.error = "failed", NOT_MADE
            db.flush()
            db.refresh(package)
    return package


def every(db: Session, project: UUID, document: UUID) -> list[Package]:
    documents.show(db, project, document)
    ids = [v.id for v in documents.versions(db, project, document)]
    query = select(Package).where(Package.project_id == project, Package.kind == "document")
    query = query.where(Package.document_version_id.in_(ids))
    return list(db.scalars(query.order_by(Package.id.desc()).limit(MOST_SHOWN)))


def shown(package: Package) -> ExportShown:
    result = package.rule_check or {}
    return ExportShown.model_validate(
        {
            "id": package.id,
            "document_id": package.options["document"],
            "version": package.options["number"],
            "status": package.status,
            "error": package.error,
            "pages": result.get("pages"),
            "checks": result.get("checks", []),
            "created_at": package.created_at,
        }
    )


def download(db: Session, project: UUID, id: UUID, type: FileType, name: str = "document") -> Link:
    package = find(db, project, id)
    query = select(Artifact.file_id).where(Artifact.project_id == project)
    file = db.scalar(query.where(Artifact.package_id == id, Artifact.path == f"{name}.{type}"))
    if package.status != "ready" or not file:
        raise Problem(409, "export_not_ready", "These files are not ready", package.error or "")
    return files.download(db, project, file, package.options["title"])


def assemble(
    saved: Sequence[tuple[str, int, str, Sequence[SavedBlock]]], pictures: dict[UUID, bytes]
) -> DocumentContent:
    """Saved sections as one document. A new page layout starts only where the layout changes."""
    parts: list[Section] = []

    def put(part: str, block: Block) -> None:
        if not parts or (parts[-1].part, parts[-1].sideways) != (part, block.sideways):
            parts.append(
                Section.model_validate({"part": part, "sideways": block.sideways, "blocks": []})
            )
        parts[-1].blocks.append(block)

    for heading, level, part, blocks in saved:
        if heading:
            sideways = blocks[0].sideways if blocks else False
            put(part, Heading(text=heading, level=level, sideways=sideways))
        for block in blocks:
            if isinstance(block, SavedFigure):
                image = pictures[block.picture]
                width = block.width_cm
                put(
                    part,
                    Figure(
                        caption=block.caption, image=image, width_cm=width, sideways=block.sideways
                    ),
                )
            else:
                put(part, block)
    return DocumentContent(sections=parts)


def _cost(text: str | None) -> int:
    """Letters, but a line break or a tab costs as much as the whole XML element that it becomes."""
    return len(text or "") + 20 * sum((text or "").count(c) for c in "\n\r\t")


def too_large(content: DocumentContent) -> str | None:
    """The files are built in the worker, where a hostile document could hold up everyone.

    So this counts what will be written, which can be far more than what was sent.
    """
    blocks = [b for part in content.sections for b in part.blocks]
    lines = {"headings": 0, "tables": 0, "figures": 0}
    listed = {"headings": 0, "tables": 0, "figures": 0}
    letters = pictures = 0
    for block in blocks:
        name, kind = None, "headings"
        if isinstance(block, Heading):
            name, kind = block.text, "headings"
        elif isinstance(block, Table):
            name, kind = block.caption, "tables"
            letters += sum(_cost(cell.text) for row in block.rows for cell in row)
        elif isinstance(block, Figure):
            name, kind = block.caption, "figures"
            pictures += len(block.image)  # Each time it is shown, even if it is the same one.
        elif isinstance(block, Paragraph):
            letters += _cost(block.marker) + sum(_cost(r.text) + 20 for r in block.runs)
        if name is not None:
            letters += _cost(name)
            lines[kind] += 1
            listed[kind] += _cost(name)
    lists = [b.of for b in blocks if isinstance(b, Contents)]
    if sum(lines[of] for of in lists) > MOST_LISTED:
        return "This document has too many contents lists. Remove the ones you do not need."
    letters += sum(listed[of] for of in lists)
    if len(blocks) > MOST_BLOCKS or letters > MOST_LETTERS:
        return "This document is too long to export in one piece. Split it into smaller documents."
    if pictures > MOST_PICTURES:
        return PICTURES_TOO_LARGE
    return None


def saved_content(project: UUID, document: UUID, version: UUID) -> DocumentContent | str:
    """The saved version with its pictures, or the reason why it cannot be a file."""
    with transaction(project=project) as db:
        inside = documents.version(db, project, document, version)[1]
        found = documents.show(db, project, document)
        kind: Kind = "proposal" if found.kind == "proposal" else "dissertation"
        texts = [(v.heading, v.level, v.part, documents.blocks_of(v.content)) for v in inside]
        style = references.style_of(db, project, kind)
        saved = references.styled(style, references.library(db, project), texts).sections
        wanted = {b.picture for *_, blocks in saved for b in blocks if isinstance(b, SavedFigure)}
        kept_pictures = files.picture_files(db, project, wanted)
    if not any(heading or blocks for heading, _, _, blocks in saved):
        return "This document is empty. Write something first."
    if sum(file.size for file in kept_pictures) > MOST_PICTURES:
        return PICTURES_TOO_LARGE
    pictures = {file.id: files.read_kept(file) for file in kept_pictures}
    try:
        content = assemble(saved, pictures)
    except ValidationError:
        return "This document changes page direction too often to export."
    return too_large(content) or content


@jobs.handles("document_export", "slow")
def _make(job: Job) -> None:
    """Safe to run twice: the same files keep their IDs, and the result is saved only once."""
    if not job.project_id:
        raise jobs.CannotFinish("This job names no project.")
    project, id = job.project_id, UUID(job.input["export"])
    with transaction(project=project) as db:
        package = find(db, project, id)
        if package.status != "preparing" or not package.document_version_id:
            return
        options = package.options
        version = package.document_version_id
    content = saved_content(project, UUID(options["document"]), version)
    if isinstance(content, str):
        fail(project, id, content)
        return
    rules = FormatRules.model_validate(options["format"])
    try:
        done = export(content, rules)
        measured = Measured.model_validate_json(measure_pdf(done.pdf))
    except Exception:  # Whatever it was, the researcher must hear of it.
        if job.attempts >= job.max_attempts:
            fail(project, id, NOT_MADE)
        raise
    words, abstract = count_words(content)
    pages = len(done.numbers)
    checks = check_pages(measured, rules, done.numbers)
    checks += check_length(options["limits"], pages - done.front, words, abstract)
    made = {"document.docx": done.docx, "document.pdf": done.pdf}
    kept = keep(project, made)
    with transaction(project=project) as db:
        package = find(db, project, id, lock=True)
        if package.status != "preparing":
            return
        add_artifacts(db, project, id, kept)
        package.rule_check = {"pages": pages, "checks": [c.model_dump(mode="json") for c in checks]}
        package.status = "ready"
        write_down(
            db, "export.made", actor=None, kind="system", project=project, target=("export", id)
        )


def keep(project: UUID, made: Mapping[str, bytes]) -> dict[str, tuple[UUID, bytes]]:
    """The files are stored first, so that a row never points to nothing."""
    out: dict[str, tuple[UUID, bytes]] = {}
    for path, data in made.items():
        type: FileType = "docx" if path.endswith(".docx") else "pdf"
        out[path] = files.keep_export(project, data, type), sha256(data).digest()
    return out


def add_artifacts(
    db: Session, project: UUID, package: UUID, kept: Mapping[str, tuple[UUID, bytes]]
) -> None:
    for path, (file, digest) in kept.items():
        db.add(
            Artifact(
                project_id=project,
                package_id=package,
                path=path,
                file_id=file,
                sha256=digest,
                status="included",
            )
        )


def fail(project: UUID, id: UUID, why: str) -> bool:
    """False if it had ended before."""
    with transaction(project=project) as db:
        package = db.get_one(Package, id, with_for_update=True)
        if package.status != "preparing":
            return False
        package.status, package.error = "failed", why
        return True
