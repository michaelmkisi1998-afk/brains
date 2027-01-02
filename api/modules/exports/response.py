"""The response table for the supervisor, and a copy of the document that shows what was changed.

The pages come from the finished PDF of that copy, so they are right for this version. The colour
does not move a single line, so they are right for the plain export of the same version, too.
"""

from collections.abc import Mapping, Sequence
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from core import jobs, switches
from core.activity import write_down
from core.database import new_id, transaction
from core.models import Job
from core.problems import Problem, not_found
from core.sandbox import FileType
from core.store import Link
from modules.documents import service as documents
from modules.documents.schemas import (
    Block,
    Cell,
    DocumentContent,
    Heading,
    Paragraph,
    Run,
    Section,
    Table,
)
from modules.exports import service
from modules.exports.builder import Extra
from modules.exports.models import Package
from modules.exports.render import export
from modules.exports.schemas import ResponseShown
from modules.feedback import service as feedback
from modules.feedback.schemas import CommentShown, CommentWithChanges
from modules.rule_pack import service as rule_pack
from modules.rule_pack.schemas import FormatRules, Kind

Which = Literal["table", "changes"]
KIND = "response_table"
WIDTHS = (1, 6, 6, 9, 2)
CLIP = 500
NONE_YET = "No change in the text"
HEADER = ("No.", "Supervisor's comment", "Researcher's reply", "What changed", "Page")


def make(db: Session, project: UUID, user: UUID, document: UUID) -> Package:
    switches.need(db, "exports")
    items = feedback.every(db, project)
    if not items:
        raise Problem(
            409, "no_comments", "There are no comments yet", "", "Add your supervisor's comments."
        )
    version, found = documents.snapshot(db, project, user, document, "Before a response table")
    waiting = select(Package).where(Package.project_id == project, Package.kind == KIND)
    waiting = waiting.where(Package.document_version_id == version.id)
    if same := db.scalar(waiting.where(Package.status == "preparing")):
        return same
    service.may_start(db, user)
    kind: Kind = "proposal" if found.kind == "proposal" else "dissertation"
    package = Package(
        id=new_id(),
        project_id=project,
        kind=KIND,
        document_version_id=version.id,
        created_by=user,
        options={
            "document": str(document),
            "title": f"{found.title} - response",
            "name": found.title,
            "number": version.number,
            "format": rule_pack.format_for(db, project, kind).model_dump(),
            # As they are now, so that the table does not change while it is being made.
            "comments": [i.model_dump(mode="json") for i in items],
        },
    )
    db.add(package)
    db.flush()
    db.refresh(package)
    data = {"export": str(package.id)}
    name = service.making(package.id)
    jobs.start(db, KIND, data, user=user, project=project, dedupe=name)
    write_down(db, "response.asked", actor=user, project=project, target=("export", package.id))
    return package


def shown(package: Package) -> ResponseShown:
    comments = package.options["comments"]
    return ResponseShown.model_validate(
        {
            "id": package.id,
            "document_id": package.options["document"],
            "version": package.options["number"],
            "status": package.status,
            "error": package.error,
            "comments": len(comments),
            "open": sum(c["status"] == "open" for c in comments),
            "created_at": package.created_at,
        }
    )


def show(db: Session, project: UUID, id: UUID) -> Package:
    package = service.show(db, project, id)
    if package.kind != KIND:
        raise not_found()
    return package


def every(db: Session, project: UUID, document: UUID) -> list[Package]:
    ids = [v.id for v in documents.versions(db, project, document)]
    query = select(Package).where(Package.project_id == project, Package.kind == KIND)
    query = query.where(Package.document_version_id.in_(ids)).order_by(Package.id.desc())
    return list(db.scalars(query.limit(service.MOST_SHOWN)))


def download(db: Session, project: UUID, id: UUID, which: Which, type: FileType) -> Link:
    show(db, project, id)
    return service.download(db, project, id, type, which)


# Making the files


Saved = Sequence[tuple[UUID, str, Sequence[str]]]
"""Each section of the version: its ID, its heading, and the words of each block."""


def places(
    comments: Sequence[CommentWithChanges], saved: Saved
) -> tuple[dict[int, str], dict[int, set[str]]]:
    """Which blocks to colour, and which of them belong to which comment number."""
    changed: dict[int, str] = {}
    of: dict[int, set[str]] = {c.number: set() for c in comments}
    at = 0
    for section, heading, blocks in saved:
        lines = [*([heading] if heading else []), *blocks]
        for comment in comments:
            for change in comment.changes:
                if change.section_id != section or not lines:
                    continue
                new = set(change.after)
                # If words were only taken out, the start of the section is the place.
                for n in [n for n, line in enumerate(lines) if line in new] or [0]:
                    name = changed.setdefault(at + n, f"changed{at + n}")
                    of[comment.number].add(name)
        at += len(lines)
    return changed, of


def _clip(lines: Sequence[str]) -> str:
    text = " ".join(" ".join(lines).split())
    return text if len(text) <= CLIP else text[:CLIP].rsplit(" ", 1)[0] + " …"


def _what(comment: CommentWithChanges) -> str:
    out: list[str] = []
    for change in comment.changes:
        parts = [f"In {change.section_name}."]
        if change.before:
            parts.append(f"Before: {_clip(change.before)}")
        parts.append(f"Now: {_clip(change.after)}" if change.after else "This was taken out.")
        out.append(" ".join(parts))
    return "  ".join(out) or NONE_YET


def table(
    name: str, number: int, comments: Sequence[CommentWithChanges], pages: Mapping[int, str]
) -> tuple[DocumentContent, Extra]:
    def words(text: str) -> Paragraph:
        return Paragraph(runs=[Run(text=text)], sideways=True)

    rows = [[Cell(text=h) for h in HEADER]]
    for c in comments:
        reply = c.reply or "No reply yet"
        state = "OPEN. " if c.status == "open" else ""
        text = (str(c.number), c.comment, state + reply, _what(c), pages.get(c.number) or "-")
        rows.append([Cell(text=" ".join(t.split())) for t in text])
    waiting = [str(c.number) for c in comments if c.status == "open"]
    count = (
        f"Comments still open: {', '.join(waiting)}." if waiting else "Every comment is resolved."
    )
    blocks: list[Block] = [
        Heading(level=1, text="Response to the supervisor's comments", sideways=True),
        words(f"{name}, version {number}"),
        words(count),
        Table(columns=len(HEADER), rows=rows, sideways=True),
    ]
    content = DocumentContent(sections=[Section(part="body", sideways=True, blocks=blocks)])
    return content, Extra(widths={3: WIDTHS})


@jobs.handles(KIND, "slow")
def _make(job: Job) -> None:
    if not job.project_id:
        raise jobs.CannotFinish("This job names no project.")
    project, id = job.project_id, UUID(job.input["export"])
    with transaction(project=project) as db:
        package = service.find(db, project, id)
        if package.status != "preparing" or not package.document_version_id:
            return
        options, version = package.options, package.document_version_id
        inside = documents.version(db, project, UUID(options["document"]), version)[1]
        saved = [
            (
                v.section_id,
                v.heading,
                [documents.words([b]) for b in documents.blocks_of(v.content)],
            )
            for v in inside
        ]
        now = {section: (heading, blocks) for section, heading, blocks in saved}
        items = [CommentShown.model_validate(c) for c in options["comments"]]
        comments = feedback.with_changes(db, project, items, now)
    content = service.saved_content(project, UUID(options["document"]), version)
    if isinstance(content, str):
        service.fail(project, id, content)
        return
    rules = FormatRules.model_validate(options["format"])
    changed, of = places(comments, saved)
    try:
        copy = export(content, rules, Extra(changed=changed))
        pages = {
            number: ", ".join(
                dict.fromkeys(copy.labels[n] or str(copy.pages[n]) for n in _in_order(names))
            )
            for number, names in of.items()
        }
        rows, widths = table(options["name"], options["number"], comments, pages)
        listed = export(rows, rules, widths)
    except Exception:  # Whatever it was, the researcher must hear of it.
        if job.attempts >= job.max_attempts:
            service.fail(project, id, service.NOT_MADE)
        raise
    made = {
        "table.docx": listed.docx,
        "table.pdf": listed.pdf,
        "changes.docx": copy.docx,
        "changes.pdf": copy.pdf,
    }
    kept = service.keep(project, made)
    with transaction(project=project) as db:
        package = service.find(db, project, id, lock=True)
        if package.status != "preparing":
            return
        service.add_artifacts(db, project, id, kept)
        package.status = "ready"
        target = ("export", id)
        write_down(db, "response.made", actor=None, kind="system", project=project, target=target)


def _in_order(names: set[str]) -> list[str]:
    return sorted(names, key=lambda n: int(n.removeprefix("changed")))
