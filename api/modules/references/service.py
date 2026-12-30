"""The reference library. A source is called verified only after the suppliers confirmed it.

The browser may say what a source is, and never that it is real. Every new or changed source is
looked up again by the worker, and each supplier's answer is kept as proof.
"""

from collections.abc import Generator, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from threading import Lock
from typing import Any, cast
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from core import files, jobs
from core.activity import write_down
from core.database import new_id, transaction
from core.models import Job
from core.problems import Problem, changed_elsewhere, not_found
from core.queue import count
from core.repeats import once
from modules.documents import service as documents
from modules.documents.schemas import Cite
from modules.references import checking, reading, regions
from modules.references import search as suppliers
from modules.references.citing import as_runs as as_runs
from modules.references.citing import book as book
from modules.references.citing import cites as cites
from modules.references.citing import library as library
from modules.references.citing import styled as styled
from modules.references.library import (
    CiteShown,
    CitesShown,
    Coverage,
    Library,
    NewReference,
    ReferenceText,
    Written,
    WrittenAdded,
)
from modules.references.library import ReferenceShown as ReferenceShown
from modules.references.models import Reference, ReferenceCheck, ReferenceObjective
from modules.references.schemas import Checked, Details, Found, SupplierName, doi_in
from modules.references.styles import Style
from modules.references.suppliers import search_words
from modules.research import service as research
from modules.rule_pack import service as rule_pack
from modules.rule_pack.schemas import Kind

MOST = 1000
MOST_SEARCHING = 6
"""A search holds a part of the server for up to 27 seconds. The rest must stay free for others."""
_searching: set[UUID] = set()
_door = Lock()
SEARCHES_AN_HOUR = 60
CHECKS_A_DAY = 500
SUPPLIERS: tuple[SupplierName, ...] = ("openalex", "crossref", "semantic_scholar")
LOCAL = {"africa", "east_africa"}


# Reading


def _all(db: Session, project: UUID) -> list[Reference]:
    query = select(Reference).where(Reference.project_id == project)
    return list(db.scalars(query.where(Reference.removed_at.is_(None)).order_by(Reference.id)))


def find(db: Session, project: UUID, id: UUID, *, lock: bool = False) -> Reference:
    query = select(Reference).where(Reference.project_id == project, Reference.id == id)
    query = query.where(Reference.removed_at.is_(None))
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    if found := db.scalar(query):
        return found
    raise not_found()


def details_of(row: Reference) -> Details:
    return Details.model_validate(row.csl)


def _latest(db: Session, project: UUID) -> dict[UUID, tuple[datetime, Checked]]:
    """The last check of each source. Only one row of a check holds the whole answer."""
    query = select(ReferenceCheck).where(ReferenceCheck.project_id == project)
    query = query.where(ReferenceCheck.response.is_not(None))
    query = query.ext(distinct_on(ReferenceCheck.reference_id))
    order = (ReferenceCheck.reference_id, ReferenceCheck.retrieved_at.desc(), ReferenceCheck.id)
    return {
        row.reference_id: (row.retrieved_at, Checked.model_validate(row.response))
        for row in db.scalars(query.order_by(*order))
    }


def _links(db: Session, project: UUID) -> dict[UUID, list[UUID]]:
    out: dict[UUID, list[UUID]] = {}
    query = select(ReferenceObjective).where(ReferenceObjective.project_id == project)
    for row in db.scalars(query.order_by(ReferenceObjective.id)):
        out.setdefault(row.reference_id, []).append(row.objective_id)
    return out


def _name(id: UUID) -> str:
    return f"reference:{id}"


def _busy(db: Session, project: UUID) -> dict[str, str]:
    if db.info.get("look_only"):
        return {}  # Jobs are closed to the owner's look.
    query = select(Job).where(Job.project_id == project, Job.kind == "reference_check")
    query = query.ext(distinct_on(Job.dedupe_key)).order_by(Job.dedupe_key, Job.created_at.desc())
    states = {"queued": "checking", "running": "checking", "failed": "failed"}
    return {j.dedupe_key or "": states[j.status] for j in db.scalars(query) if j.status in states}


def _shown(
    row: Reference,
    last: tuple[datetime, Checked] | None,
    objectives: list[UUID],
    state: str | None,
) -> ReferenceShown:
    done = last[1] if last else None
    return ReferenceShown(
        id=row.id,
        row_version=row.row_version,
        details=details_of(row),
        region=row.region,  # pyright: ignore[reportArgumentType]
        verification=row.verification,  # pyright: ignore[reportArgumentType]
        access_level=row.access_level,  # pyright: ignore[reportArgumentType]
        file_id=row.file_id,
        objective_ids=objectives,
        checking=state,  # pyright: ignore[reportArgumentType]
        checked_at=last[0] if last else None,
        explanation=done.explanation if done else None,
        differences=done.differences if done else [],
        missing=done.missing if done else [],
        retracted=done.retracted if done else None,
        real=Details.model_validate(done.work.model_dump()) if done and done.work else None,
        abstract=done.work.abstract if done and done.work else None,
        open_copy=done.work.open_copy if done and done.work else None,
    )


def every(db: Session, project: UUID) -> Library:
    busy = _busy(db, project)  # First: see jobs.newest.
    rows, last, links = _all(db, project), _latest(db, project), _links(db, project)
    for name, state in busy.items():
        if state == "checking":
            jobs.newest(db, name)  # Sends a lost one again.
    items = [_shown(r, last.get(r.id), links.get(r.id, []), busy.get(_name(r.id))) for r in rows]
    items.sort(key=lambda r: (_first(r.details), r.details.year or 9999, r.details.title))
    return Library(items=items, coverage=_coverage(db, project, items))


def _first(details: Details) -> str:
    people = details.authors or details.editors
    return people[0].family.casefold() if people else details.title.casefold()


def _coverage(db: Session, project: UUID, items: Sequence[ReferenceShown]) -> list[Coverage]:
    """For each specific objective: from global, through the region, to Tanzania."""
    out: list[Coverage] = []
    for part in research.every(db, project):
        if part.kind != "objective" or part.details["scope"] != "specific":
            continue
        if part.status != "confirmed":
            continue
        here = [r for r in items if part.id in r.objective_ids]
        found = [r.region for r in here]
        out.append(
            Coverage(
                objective_id=part.id,
                objective=part.content,
                sources=len(here),
                worldwide=found.count("global"),
                regional=sum(r in LOCAL for r in found),
                tanzanian=found.count("tanzania"),
                unplaced=found.count(None),
            )
        )
    return out


def show(db: Session, project: UUID, id: UUID) -> ReferenceShown:
    job = jobs.newest(db, _name(id))
    row = find(db, project, id)
    waiting = job and job.status in ("queued", "running")
    state = "checking" if waiting else "failed" if job and job.status == "failed" else None
    links = _links(db, project).get(id, [])
    return _shown(row, _latest(db, project).get(id), links, state)


def style_of(db: Session, project: UUID, kind: Kind) -> Style:
    """How this university wants its citations."""
    found = rule_pack.show(db, project, kind).rules
    value = next((r.value for r in found if r.key == "citation_style"), None)
    return "vancouver" if value == "vancouver" else "apa"


def look_of(
    db: Session, project: UUID, document: UUID, section: UUID, new: Sequence[Cite]
) -> CitesShown:
    """How the citations of one section look, with the numbers and letters that they have in the
    whole document. Nothing is saved."""
    whole = documents.show(db, project, document)
    documents.section(db, project, document, section)
    known = library(db, project)
    order: list[UUID] = []
    for row in documents.sections(db, project, document):
        here = new if row.id == section else cites(documents.blocks_of(row.draft_content))
        order += [s.reference_id for c in here for s in c.sources]
    style = style_of(db, project, cast("Kind", whole.kind))
    cited = book(style, known, order)
    shown = [CiteShown(id=c.id, runs=as_runs(cited, c)) for c in new]
    return CitesShown(style=style, cites=shown)


# Searching


def _full(title: str) -> Problem:
    return Problem(429, "search_busy", title, "Nothing was lost.", "Try again shortly.", wait=5)


@contextmanager
def a_turn(user: UUID) -> Generator[None]:
    """One search at a time for each person, and a few for everyone. Nobody waits in line, because
    waiting would hold the server just as long."""
    with _door:
        if user in _searching:
            raise _full("Your last search is still running")
        if len(_searching) >= MOST_SEARCHING:
            raise _full("Many people are searching just now")
        _searching.add(user)
    try:
        yield
    finally:
        with _door:
            _searching.discard(user)


def may_search(user: UUID) -> None:
    if count(f"source_search:{user}", 3600) > SEARCHES_AN_HOUR:
        raise Problem(
            429,
            "too_many_searches",
            "That is too many searches for one hour",
            "The suppliers of this information limit how often BRAINS may ask.",
            "Try again in an hour.",
            wait=3600,
        )


def search(about: str) -> Found:
    """Up to 27 seconds, so give the database back before calling it."""
    return suppliers.look_up(about) if doi_in(about) else suppliers.search(about)


# Changing


def _hold(db: Session, project: UUID) -> None:
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(f"library:{project}", 0))))


def _may_check(user: UUID, amount: int = 1) -> None:
    if count(f"source_check:{user}", 86400, amount) > CHECKS_A_DAY:
        raise Problem(
            429,
            "too_many_checks",
            "That is too many checks for one day",
            f"BRAINS looks up at most {CHECKS_A_DAY} sources a day for each person.",
            "Try again tomorrow.",
            wait=86400,
        )


def _fill(row: Reference, details: Details) -> None:
    row.item_type, row.title, row.year = details.type, details.title, details.year
    row.authors = [a.model_dump() for a in details.authors]
    row.container_title = details.venue or None
    row.doi, row.url = doi_in(details.doi) or None, details.url or None
    row.csl = details.model_copy(update={"doi": row.doi or ""}).model_dump(mode="json")


def _twice(db: Session, project: UUID, details: Details, but: UUID | None = None) -> UUID | None:
    if doi := doi_in(details.doi):
        query = select(Reference.id).where(Reference.project_id == project, Reference.doi == doi)
        return db.scalar(query.where(Reference.removed_at.is_(None), Reference.id != but))
    return None


def _start_check(db: Session, project: UUID, user: UUID, id: UUID) -> None:
    data = {"reference": str(id)}
    jobs.start(db, "reference_check", data, user=user, project=project, dedupe=_name(id))


def _new(db: Session, project: UUID, user: UUID, details: Details, id: UUID) -> Reference:
    row = Reference(id=id, project_id=project, created_by=user)
    _fill(row, details)
    row.region = regions.guess(details.title, None)
    db.add(row)
    db.flush()
    write_down(db, "reference.added", actor=user, project=project, target=("reference", id))
    _start_check(db, project, user, id)
    return row


def _room(db: Session, project: UUID, more: int) -> None:
    if len(_all(db, project)) + more > MOST:
        raise Problem(409, "too_many_references", "This library is full", f"It holds {MOST}.")


def _same_doi() -> Problem:
    return Problem(409, "already_there", "This source is already in your library")


def add(
    db: Session, project: UUID, user: UUID, body: NewReference, key: str | None = None
) -> ReferenceShown:
    id = new_id()
    if first := once(db, user, f"reference.add:{project}", key, body, id):
        return show(db, project, first)
    _hold(db, project)
    _room(db, project, 1)
    if _twice(db, project, body.details):
        raise _same_doi()
    _may_check(user)
    _new(db, project, user, body.details, id)
    _put_objectives(db, project, user, id, body.objective_ids)
    return show(db, project, id)


def add_written(
    db: Session, project: UUID, user: UUID, body: Written, key: str | None = None
) -> WrittenAdded:
    """A pasted list, one source on each line. What cannot be read is given back, not guessed."""
    if once(db, user, f"reference.paste:{project}", key, body, new_id()):
        return WrittenAdded(added=0, already=0, unreadable=[])
    _hold(db, project)
    out = WrittenAdded(added=0, already=0, unreadable=[])
    lines = [line.strip() for line in body.text.splitlines() if line.strip()]
    if len(lines) > 100:
        raise Problem(422, "too_many_lines", "Paste at most 100 sources at a time")
    _room(db, project, len(lines))
    _may_check(user, len(lines))
    here = {(r.title.casefold(), r.year) for r in _all(db, project)}
    for line in lines:
        claim = reading.read(line) if len(line) <= checking.LONGEST else None
        if not claim:
            out.unreadable.append(line[:300])
            continue
        details = Details(
            title=claim.title,
            authors=claim.authors,
            year=claim.year,
            venue=claim.journal,
            volume=claim.volume,
            issue=claim.issue,
            pages=claim.pages,
            doi=claim.doi,
        )
        name = (details.title.casefold(), details.year)
        if name in here or _twice(db, project, details):
            out.already += 1
            continue
        here.add(name)
        _new(db, project, user, details, new_id())
        out.added += 1
    return out


def change(
    db: Session, project: UUID, user: UUID, id: UUID, body: ReferenceText, version: int
) -> ReferenceShown:
    _hold(db, project)
    row = find(db, project, id, lock=True)
    if row.row_version != version:
        raise changed_elsewhere()
    row.region = body.region
    if body.details.model_dump(mode="json") != row.csl:
        if _twice(db, project, body.details, id):
            raise _same_doi()
        _may_check(user)
        _fill(row, body.details)
        row.verification = "unverified"  # What was confirmed is not what it says now.
        _start_check(db, project, user, id)
    db.flush()
    _put_objectives(db, project, user, id, body.objective_ids)
    db.refresh(row)
    return show(db, project, id)


def _put_objectives(
    db: Session, project: UUID, user: UUID, id: UUID, wanted: Sequence[UUID]
) -> None:
    known = {p.id for p in research.every(db, project) if p.kind == "objective"}
    if set(wanted) - known:
        raise not_found()
    db.execute(
        delete(ReferenceObjective).where(
            ReferenceObjective.project_id == project, ReferenceObjective.reference_id == id
        )
    )
    for one in dict.fromkeys(wanted):
        db.add(
            ReferenceObjective(
                id=new_id(), project_id=project, reference_id=id, objective_id=one, created_by=user
            )
        )
    db.flush()


def remove(db: Session, project: UUID, user: UUID, id: UUID) -> None:
    find(db, project, id, lock=True).removed_at = datetime.now(UTC)
    write_down(db, "reference.removed", actor=user, project=project, target=("reference", id))


def check(db: Session, project: UUID, user: UUID, id: UUID) -> ReferenceShown:
    find(db, project, id)
    _may_check(user)
    _start_check(db, project, user, id)
    return show(db, project, id)


def take_real(db: Session, project: UUID, user: UUID, id: UUID) -> ReferenceShown:
    """Uses what the suppliers say that this source is, in place of what was typed."""
    _hold(db, project)
    row = find(db, project, id, lock=True)
    last = _latest(db, project).get(id)
    if not last or not last[1].work:
        raise Problem(409, "nothing_found", "No real source was found to take over")
    details = Details.model_validate(last[1].work.model_dump())
    if _twice(db, project, details, id):
        raise _same_doi()
    _may_check(user)
    _fill(row, details)
    row.verification = "unverified"
    db.flush()
    _start_check(db, project, user, id)
    return show(db, project, id)


def have_it(db: Session, project: UUID, user: UUID, id: UUID, file: UUID | None) -> ReferenceShown:
    """The researcher has the source itself. Local reports and theses are often listed nowhere, so
    it is then marked as their own word, and never as verified."""
    row = find(db, project, id, lock=True)
    if file:
        kept = files.get(db, project, file)
        if kept.kind != "original" or kept.media_type != files.MEDIA["pdf"]:
            raise Problem(422, "not_a_pdf", "Send the source as a PDF")
        if kept.status == "rejected":
            raise Problem(409, "file_refused", "This file was refused", kept.reject_reason or "")
        row.file_id = file
    if row.verification in ("not_found", "unverified"):
        row.verification = "user_provided"
    db.flush()
    write_down(db, "reference.held", actor=user, project=project, target=("reference", id))
    return show(db, project, id)


# Looking it up


@jobs.handles("reference_check", "slow")
def _check(job: Job) -> None:
    if not job.project_id:
        raise jobs.CannotFinish("This job names no project.")
    project, id = job.project_id, UUID(job.input["reference"])
    for _ in range(3):
        with transaction(project=project) as db:
            details = details_of(find(db, project, id))
        result = checking.check_details(details)
        with transaction(project=project) as db:
            row = find(db, project, id, lock=True)
            if details_of(row) != details:
                continue  # Changed while the suppliers were looking, so this is about other words.
            _write_answers(db, row, job.user_id, result)
            if result.answer != "could_not_check":
                _keep(db, row, result)
            return
    raise jobs.CannotFinish("This source kept changing while it was looked up.")


def _write_answers(db: Session, row: Reference, user: UUID | None, result: Checked) -> None:
    now, silent = datetime.now(UTC), {m.supplier for m in result.missing}
    records = result.work.records if result.work else {}
    said = {"verified": "matched", "different": "different"}
    for n, supplier in enumerate(SUPPLIERS):
        if supplier in silent:
            answer = "no_answer"
        elif supplier in records:
            answer = said.get(result.answer, "different")
        else:
            answer = "not_found"
        whole: dict[str, Any] | None = None if n else result.model_dump(mode="json")
        db.add(
            ReferenceCheck(
                id=new_id(),
                project_id=row.project_id,
                reference_id=row.id,
                provider=supplier,
                query=row.doi or search_words(row.title),
                provider_record_id=records.get(supplier),
                answer=answer,
                retrieved_at=now,
                response=whole,
                created_by=user,
            )
        )


def _keep(db: Session, row: Reference, result: Checked) -> None:
    if result.answer == "not_found" and row.verification == "user_provided":
        return  # The researcher holds the source, and nobody has said otherwise.
    row.verification = result.answer
    work = result.work
    if result.answer != "verified" or not work:
        return
    if work.abstract and row.access_level == "metadata":
        row.access_level = "abstract"
    if row.region is None:
        row.region = regions.guess(work.title, work.abstract)
    # Only what the researcher left empty is filled in.
    old, real = details_of(row), Details.model_validate(work.model_dump())
    empty = {k for k, v in old.model_dump().items() if v in (None, "", [])} - {"accessed"}
    if _twice(db, row.project_id, real, row.id):
        empty -= {"doi"}
    _fill(row, old.model_copy(update={k: getattr(real, k) for k in empty}))
