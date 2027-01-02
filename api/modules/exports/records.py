"""The field records of one form, as a file for the researcher's own analysis.

A job reads all of them from one steady view of the database, writes the file to the disk, and only
then stores it. The records themselves are never changed, and the text as a phone sent it is never
part of an export.
"""

from secrets import token_hex
from tempfile import TemporaryFile
from typing import IO, Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from core import jobs, large_files, switches
from core.activity import write_down
from core.database import new_id, transaction
from core.models import Job
from core.problems import Problem, not_found
from core.repeats import once
from core.store import Link
from modules.exports import service
from modules.exports.models import Artifact, Package
from modules.exports.record_tables import CODE_BOOK, Layout
from modules.exports.schemas import AskRecords, RecordExportShown
from modules.exports.table_files import BOOKS, MOST_COLUMNS
from modules.fieldwork import service as fieldwork
from modules.fieldwork.service import Wanted
from modules.instruments import service as instruments
from modules.instruments.service import FieldForm

KIND = "records"
MOST_CELLS = 100_000_000
"""Records times columns, so that one export cannot hold the worker for longer than a job may."""
MOST_PIECES = 60_000
"""Questions and choices of all versions together. All of them are in memory at once."""
TOO_MANY = (
    "These are too many records for one file. Export fewer at a time, such as only the accepted "
    "ones."
)
TYPES: dict[str, large_files.LargeType] = {"csv": "zip", "xlsx": "xlsx"}


def _versions(db: Session, project: UUID, form: UUID) -> list[FieldForm]:
    """The newest first."""
    found = [v for v in instruments.versions(db, project) if v.instrument_id == form]
    found.sort(key=lambda v: -v.number)
    return [instruments.for_field(db, project, v.id) for v in found]


def _layout(forms: list[FieldForm], asked: dict[str, Any]) -> Layout:
    return Layout(forms, language=asked["language"], identifying=asked["identifying"])


def make(
    db: Session, project: UUID, user: UUID, body: AskRecords, key: str | None = None
) -> RecordExportShown:
    id = new_id()
    if first := once(db, user, f"records.export:{project}", key, body, id):
        return show(db, project, first)
    switches.need(db, "exports")
    # In one order, so that the same wish is known again.
    wish = body.model_dump(mode="json") | {"states": sorted(set(body.states))}
    waiting = select(Package).where(Package.project_id == project, Package.kind == KIND)
    for one in db.scalars(waiting.where(Package.status == "preparing")):
        if one.options["wish"] == wish:
            return shown(one)
    # Before the forms are read, which is much work for a large one.
    service.may_start(db, user)
    if instruments.pieces(db, project, body.form) > MOST_PIECES:
        raise Problem(
            *(409, "form_too_large", "This form has too many versions for one file"),
            "Together, they have too many questions and choices.",
            "Contact BRAINS support. Your records are safe.",
        )
    forms = _versions(db, project, body.form)
    if not forms:
        raise Problem(404, "form_not_found", "This published form was not found")
    asked = wish | {"language": _language(forms, body)}
    layout = _layout(forms, asked)
    if body.format == "xlsx" and max(len(t.columns) for t in layout.tables) > MOST_COLUMNS:
        raise Problem(
            *(409, "too_many_columns", "This form has too many columns for Excel"),
            f"A sheet has room for {MOST_COLUMNS:,}.",
            "Choose CSV.",
        )
    title = forms[0].version.title
    package = Package(id=id, project_id=project, kind=KIND, created_by=user)
    package.options = {"wish": wish, "asked": asked, "title": title, "left_out": layout.left_out}
    db.add(package)
    db.flush()
    db.refresh(package)
    name = service.making(id)
    jobs.start(db, "record_export", {"export": str(id)}, user=user, project=project, dedupe=name)
    details = {"form": str(body.form), "format": body.format, "identifying": body.identifying}
    target = ("export", id)
    write_down(
        db, "record_export.asked", actor=user, project=project, target=target, details=details
    )
    if body.identifying:
        write_down(db, "record_export.names_asked", actor=user, project=project, target=target)
    return shown(package)


def _language(forms: list[FieldForm], body: AskRecords) -> str | None:
    if body.choices == "values":
        return None
    known = [x for f in forms for x in f.definition["languages"]]
    if body.language and body.language not in known:
        raise Problem(422, "unknown_language", "This form was never in that language")
    return body.language or known[0]


def show(db: Session, project: UUID, id: UUID) -> RecordExportShown:
    return shown(service.show(db, project, id, (KIND,)))


def every(db: Session, project: UUID, form: UUID | None) -> list[RecordExportShown]:
    query = select(Package).where(Package.project_id == project, Package.kind == KIND)
    if form:
        query = query.where(Package.options["asked"]["form"].astext == str(form))
    rows = db.scalars(query.order_by(Package.id.desc()).limit(service.MOST_SHOWN))
    return [shown(p) for p in rows]


def shown(package: Package) -> RecordExportShown:
    asked, made = package.options["asked"], package.options.get("made", {})
    return RecordExportShown.model_validate(
        asked
        | {"id": package.id, "status": package.status, "error": package.error}
        | {"left_out": package.options["left_out"], "created_at": package.created_at}
        | {
            "records": None,
            "incomplete": None,
            "refusals_left_out": None,
            "cut": None,
            "bytes": None,
        }
        | made
    )


def download(db: Session, project: UUID, id: UUID) -> Link:
    package = service.find(db, project, id, (KIND,))
    asked = package.options["asked"]
    names = asked["identifying"]
    if db.info.get("look_only"):
        # The researcher may have marked a question as identifying after this file was made.
        closed = instruments.identifying_keys(db, project, UUID(asked["form"]))
        if names or closed - set(package.options.get("closed", ())):
            raise not_found()
    query = select(Artifact.file_id).where(Artifact.project_id == project)
    file = db.scalar(query.where(Artifact.package_id == id))
    if package.status != "ready" or not file:
        raise Problem(409, "export_not_ready", "This file is not ready", package.error or "")
    link = large_files.download(db, project, file, package.options["title"])
    if names:
        what = "record_export.names_downloaded"
        write_down(db, what, actor=db.info["user"], project=project, target=("export", id))
    return link


# Making the file


@jobs.handles("record_export", "slow")
def _make(job: Job) -> None:
    """Safe to run twice, also at the same time: only the first to finish leaves a file."""
    if not job.project_id:
        raise jobs.CannotFinish("This job names no project.")
    project, id = job.project_id, UUID(job.input["export"])
    with transaction(project=project) as db:
        package = service.find(db, project, id, (KIND,))
        if package.status != "preparing":
            return
        options = package.options
    name, tries = f"records {id}", range(1, job.attempts + 1)
    try:
        with TemporaryFile() as file:
            made = _write(project, options["asked"], file)
            if not made:
                service.fail(project, id, TOO_MANY)
                return
            kept = large_files.keep(project, name, job.attempts, file)
        mine = _finish(project, id, kept, options, made)
    except Exception:  # Whatever it was, the researcher must hear of it.
        if job.attempts >= job.max_attempts and service.fail(project, id, service.NOT_MADE):
            large_files.forget(project, name, tries)
        raise
    large_files.forget(project, name, tries[:-1] if mine else tries[-1:])


def _finish(
    project: UUID,
    id: UUID,
    kept: large_files.Stored,
    options: dict[str, Any],
    made: dict[str, Any],
) -> bool:
    """The file, its place and the result, all in one moment. False if another try was first."""
    asked = options["asked"]
    type, names = TYPES[asked["format"]], asked["identifying"]
    with transaction(project=project) as db:
        package = service.find(db, project, id, (KIND,), lock=True)
        if package.status != "preparing":
            return False
        large_files.add(db, project, kept, type, sensitive=names)
        artifact = Artifact(project_id=project, package_id=id, path=f"{KIND}.{type}")
        artifact.file_id, artifact.sha256, artifact.status = kept.id, kept.digest, "included"
        artifact.is_sensitive = names
        db.add(artifact)
        found = {name: made.pop(name) for name in ("left_out", "closed")}
        package.options = options | found | {"made": made | {"bytes": kept.size}}
        package.status = "ready"
        target = ("export", id)
        write_down(
            db, "record_export.made", actor=None, kind="system", project=project, target=target
        )
    return True


def _write(project: UUID, asked: dict[str, Any], file: IO[bytes]) -> dict[str, Any] | None:
    """Fills the file, and says what is in it. None if there are too many records."""
    wanted = Wanted(UUID(asked["form"]), tuple(asked["states"]), asked["refusals"])
    with transaction(project=project, steady=True) as db:
        layout = _layout(_versions(db, project, wanted.form), asked)
        count = fieldwork.how_many(db, project, wanted)
        if count.records * max(len(t.columns) for t in layout.tables) > MOST_CELLS:
            return None
        operators = fieldwork.operator_numbers(db, project)
        names = layout.questions_apart()
        header, *lines = layout.code_book()
        with BOOKS[asked["format"]](file) as book:
            for table in layout.tables:
                book.add_table(table.name, table.columns)
            cells = 0
            for record in fieldwork.every_record(db, project, wanted, names):
                for at, row in layout.rows(record, operators[record.operator]):
                    book.add(at, row)
                    cells += len(row)
                if cells > MOST_CELLS:  # The rows of the groups count as well.
                    return None
            last = book.add_table(CODE_BOOK, [str(name) for name in header])
            for line in lines:
                book.add(last, line)
            if asked["identifying"]:
                # Otherwise someone with a stolen copy of the database, who knows all but one phone
                # number, could make this file with each number until the checksum fits.
                book.zip.comment = token_hex(16).encode()
            book.close()
            cut = book.cut
    return {
        "records": count.records,
        "incomplete": count.incomplete,
        "refusals_left_out": count.refusals_left_out,
        "cut": cut,
        "left_out": layout.left_out,
        "closed": sorted(layout.names),
    }
