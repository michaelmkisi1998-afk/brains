"""Does each source really say what the text says that it does?

A real source is not enough. Every cited claim gets the exact words that carry it, or a warning.
The words are compared with the source itself, so a quotation that is not there is never shown.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from itertools import groupby
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import distinct_on, insert
from sqlalchemy.orm import Session

from ai import budget
from ai.gateway import Asked, For, Piece, Task
from core import files, jobs, switches
from core.activity import write_down
from core.database import new_id, transaction
from core.models import Job
from core.problems import Problem
from modules.documents import service as documents
from modules.references import service
from modules.references.claim_schemas import (
    Claims,
    ClaimShown,
    SourceSays,
    SourceVerdict,
    Verdict,
    Verdicts,
)
from modules.references.models import Citation, ClaimCheck, Passage, Reference
from modules.references.places import places

MOST_SOURCE = 200_000
"""Letters of one source that are read at a time."""
MOST_AT_ONCE = 25
"""Claims about one source in one question."""
CHECK = Task("claim_check", "1", Verdicts, most_tokens=12_000)
QUESTION = """The material holds one source, and claims from a researcher's text that cite it. For \
each claim, say whether this source supports it.

- supported: the source says this, with the same people, place, numbers and strength.
- partly_supported: it says some of this, or something weaker, or about other people or places.
- not_supported: it does not say this, or says the opposite.
- For the first two, copy the exact words of the source that carry the claim, 5 to 60 words in one \
piece, letter for letter. Leave the quote empty for the third.
- Judge only by the words in the material. Do not use what you know about the source otherwise.
- In the explanation, say in one or two plain sentences what fits and what does not.

Answer every one of these claims once: {ids}"""
NO_TEXT = (
    "BRAINS has not read this source, so nobody has checked that it says this. Send it as a PDF, "
    "then check again."
)


@dataclass(frozen=True)
class Spot:
    """One claim that leans on one source."""

    section: UUID
    heading: str
    node: str
    claim: str
    reference: UUID


@dataclass(frozen=True)
class Source:
    read_from: str
    pages: list[tuple[int | None, str]]
    whole: bool = True
    """False if only the pages nearest to the claims were read."""
    file: UUID | None = None
    """The PDF that was opened for this, also if nobody could read it."""


def spots(sections: Iterable[tuple[UUID, str, Sequence[object]]]) -> list[Spot]:
    out: list[Spot] = []
    for id, heading, content in sections:
        for place in places(documents.blocks_of(list(content))):
            for source in place.cite.sources:
                out.append(Spot(id, heading, place.cite.id, place.claim, source.reference_id))
    return list(dict.fromkeys(out))


def _now(db: Session, project: UUID, document: UUID) -> list[Spot]:
    rows = documents.sections(db, project, document)
    return spots((r.id, r.heading or "The first pages", r.draft_content) for r in rows)


Known = dict[tuple[str, UUID, str], tuple[ClaimCheck, Passage | None]]


def _checks(db: Session, project: UUID) -> Known:
    """The newest check of each claim, by its words. A changed sentence was never checked."""
    query = (
        select(ClaimCheck, Citation, Passage)
        .join(Citation, Citation.id == ClaimCheck.citation_id)
        .outerjoin(Passage, Passage.id == ClaimCheck.passage_id)
        .where(ClaimCheck.project_id == project)
        .ext(distinct_on(Citation.node_id, Citation.reference_id, ClaimCheck.claim_text))
        .order_by(
            *(Citation.node_id, Citation.reference_id, ClaimCheck.claim_text),
            ClaimCheck.created_at.desc(),
            ClaimCheck.id.desc(),
        )
    )
    return {
        (cite.node_id, cite.reference_id, check.claim_text): (check, passage)
        for check, cite, passage in db.execute(query)
    }


# Showing


def _job(document: UUID) -> str:
    return f"claims:{document}"


def _warning(row: Reference | None, check: ClaimCheck | None) -> str | None:
    if row is None or row.removed_at is not None:
        return "This source is not in your library any more."
    said = {
        "not_found": "Nobody could find this source. It may be wrong or made up.",
        "different": "This source is not written as the real one is. Correct it first.",
        "unverified": "Nobody has confirmed yet that this source is real.",
    }
    if row.verification in said:
        return said[row.verification]
    if check is None:
        return "Nobody has checked yet that the source says this."
    verdicts = {
        "partly_supported": "The source supports only a part of this.",
        "not_supported": "The source does not say this.",
        "no_full_text": NO_TEXT,
    }
    return verdicts.get(check.verdict)


def every(db: Session, project: UUID, document: UUID) -> Claims:
    documents.show(db, project, document)
    job = jobs.newest(db, _job(document))
    found, known = _now(db, project, document), _checks(db, project)
    query = select(Reference).where(Reference.project_id == project)
    here = {r.id: r for r in db.scalars(query)}
    out: list[ClaimShown] = []
    for (section, node, claim), group in groupby(found, lambda s: (s.section, s.node, s.claim)):
        said: list[SourceSays] = []
        heading = ""
        for spot in group:
            heading = spot.heading
            row = here.get(spot.reference)
            check, passage = known.get((node, spot.reference, claim), (None, None))
            said.append(
                SourceSays(
                    reference_id=spot.reference,
                    title=row.title if row else "A source that was removed",
                    verdict=check.verdict if check else None,  # pyright: ignore[reportArgumentType]
                    explanation=check.explanation if check else None,
                    passage=passage.passage if passage else None,
                    page=passage.page if passage else None,
                    read_from=passage.read_from if passage else None,  # pyright: ignore[reportArgumentType]
                    warning=_warning(row, check),
                )
            )
        out.append(
            ClaimShown(
                section_id=section, section_name=heading, cite_id=node, claim=claim, sources=said
            )
        )
    state = job.status if job else None
    return Claims(
        claims=out,
        checking=state in ("queued", "running"),
        failed=(job.error_detail or "BRAINS could not check just now. Try again.")
        if job and state == "failed"
        else None,
    )


# Checking


def start(db: Session, project: UUID, user: UUID, document: UUID) -> Claims:
    switches.need(db, "ai")
    if not _now(db, project, document):
        raise Problem(
            409,
            "nothing_cited",
            "This document cites nothing from your library",
            "BRAINS checks only citations that were put in from the library.",
            "Put your sources in the library, and cite them from there.",
        )
    if not jobs.look(db, _job(document)):
        budget.may_start(db, user)
        version, _ = documents.snapshot(db, project, user, document, "Before the sources check")
        data = {"document": str(document), "version": str(version.id)}
        name = _job(document)
        jobs.start(db, "claim_check", data, user=user, project=project, dedupe=name)
        target = ("document_version", version.id)
        write_down(db, "claims.check_asked", actor=user, project=project, target=target)
    return every(db, project, document)


@jobs.handles("claim_check", "slow")
def _check(job: Job) -> None:
    """Each source is saved on its own, so a job that stops goes on where it was."""
    if not job.project_id or not job.user_id:
        raise jobs.CannotFinish("This job names no project.")
    project, who = job.project_id, For(job.project_id, job.user_id, job.id)
    document, version = UUID(job.input["document"]), UUID(job.input["version"])
    with transaction(project=project) as db:
        inside = documents.version(db, project, document, version)[1]
        versions = {v.section_id: v.id for v in inside}
        found = spots((v.section_id, v.heading, v.content) for v in inside)
        cited = _keep_citations(db, project, job.user_id, versions, found)
        known = _checks(db, project)
        ids = {s.reference for s in found}
        query = select(Reference).where(Reference.project_id == project, Reference.id.in_(ids))
        rows = {r.id: r for r in db.scalars(query.where(Reference.removed_at.is_(None)))}
    for id, row in rows.items():
        # Nobody pays twice for the same answer. Only a PDF that arrived since is a reason to ask
        # again.
        claims: dict[tuple[str, str], Spot] = {}
        for spot in found:
            if spot.reference == id and not _settled(known, spot, row):
                claims.setdefault((spot.node, spot.claim), spot)
        if not claims:
            continue
        wanted = list(claims.values())
        source = _source(project, row, [s.claim for s in wanted])
        for at in range(0, len(wanted), MOST_AT_ONCE):
            part = wanted[at : at + MOST_AT_ONCE]
            answers = _ask(who, row, source, part) if source else {}
            with transaction(project=project) as db:
                for spot in part:
                    citation = cited[spot.section, spot.node, id]
                    _write(db, project, job.user_id, citation, spot, source, answers.get(spot))


def _settled(known: Known, spot: Spot, row: Reference) -> bool:
    check, _ = known.get((spot.node, spot.reference, spot.claim), (None, None))
    if check is None or check.verdict == "no_full_text":
        return False
    return row.file_id is None or check.file_id == row.file_id


def _keep_citations(
    db: Session, project: UUID, user: UUID, versions: dict[UUID, UUID], found: Sequence[Spot]
) -> dict[tuple[UUID, str, UUID], UUID]:
    query = select(Reference.id).where(Reference.project_id == project)
    own = set(db.scalars(query))
    for spot in found:
        if spot.reference in own:
            row = {"id": new_id(), "project_id": project, "created_by": user, "node_id": spot.node}
            row |= {"section_version_id": versions[spot.section], "reference_id": spot.reference}
            db.execute(insert(Citation).values(row).on_conflict_do_nothing())
    sections = {v: s for s, v in versions.items()}
    saved = select(Citation).where(Citation.project_id == project)
    saved = saved.where(Citation.section_version_id.in_(list(versions.values())))
    return {
        (sections[c.section_version_id], c.node_id, c.reference_id): c.id for c in db.scalars(saved)
    }


def _source(project: UUID, row: Reference, claims: Sequence[str]) -> Source | None:
    """The whole text if the researcher sent it, else the abstract of a source that is real."""
    opened: UUID | None = None
    if row.file_id:
        with transaction(project=project) as db:
            file = files.get(db, project, row.file_id)
        if file.status in ("clean", "rejected"):
            opened = row.file_id
        if file.status == "clean":
            try:
                pages = documents.pages_of(files.read_kept(file))
            except documents.CannotRead:
                pages = []
            if any(text.strip() for _, text in pages):
                with transaction(project=project) as db:
                    service.find(db, project, row.id, lock=True).access_level = "full_text"
                return replace(_nearest(pages, claims), file=opened)
    if row.verification != "verified":
        return None  # The abstract may belong to another work.
    with transaction(project=project) as db:
        abstract = service.show(db, project, row.id).abstract
    return Source("abstract", [(None, abstract)], file=opened) if abstract else None


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", text.lower()) if len(w) > 3 or w.isdigit()}


def _nearest(pages: list[tuple[int | None, str]], claims: Sequence[str]) -> Source:
    if sum(len(text) for _, text in pages) <= MOST_SOURCE:
        return Source("full_text", pages)
    wanted = _words(" ".join(claims))
    order = sorted(range(len(pages)), key=lambda n: (-len(wanted & _words(pages[n][1])), n))
    chosen, room = set[int](), MOST_SOURCE
    for n in order:
        room -= len(pages[n][1])
        if room < 0:
            break
        chosen.add(n)
    return Source("full_text", [p for n, p in enumerate(pages) if n in chosen], whole=False)


def _ask(
    who: For, row: Reference, source: Source, wanted: Sequence[Spot]
) -> dict[Spot, SourceVerdict]:
    text = "\n\n".join(f"[page {n}]\n{t}" if n else t for n, t in source.pages)
    numbered = {f"C{n}": spot for n, spot in enumerate(wanted, 1)}
    claims = "\n".join(f"{key}: {spot.claim}" for key, spot in numbered.items())
    kind = "The whole source" if source.read_from == "full_text" else "Only its abstract"
    pieces = [Piece("source", row.id, f"{kind}: {row.title}", text)]
    pieces.append(Piece("claims", who.job or row.id, "The researcher's claims", claims))

    def check(answer: Verdicts) -> list[str]:
        ids = [v.claim_id for v in answer.verdicts]
        out: list[str] = []
        if sorted(ids) != sorted(numbered):
            out.append("Answer every claim exactly once, by its own ID")
        for one in answer.verdicts:
            if one.verdict != "not_supported" and not find(source.pages, one.quote or ""):
                out.append(f"The quote for {one.claim_id} is not word for word in the source")
        return out

    answer = Asked(who, pieces).ask(CHECK, QUESTION.format(ids=", ".join(numbered)), check)
    return {numbered[v.claim_id]: v for v in answer.verdicts}


def _even(text: str) -> str:
    text = re.sub("[\u2018\u2019]", "'", re.sub("[\u201c\u201d]", '"', text))
    return " ".join(re.sub("[\u2010-\u2014]", "-", text).lower().split())


def find(pages: Sequence[tuple[int | None, str]], quote: str) -> tuple[int | None] | None:
    """The page on which these words stand, in a pair of its own because a page may be unknown.
    Nothing if the source does not have them, in one piece and in this order."""
    wanted = _even(quote).strip(' ".')
    if len(wanted.split()) < 4:
        return None
    whole, starts = "", list[tuple[int, int | None]]()
    for number, text in pages:
        starts.append((len(whole), number))
        whole += _even(text) + " "
    at = whole.find(wanted)
    if at < 0:
        return None
    return ([number for start, number in starts if start <= at][-1],)


def _write(
    db: Session,
    project: UUID,
    user: UUID,
    citation: UUID,
    spot: Spot,
    source: Source | None,
    said: SourceVerdict | None,
) -> None:
    passage: UUID | None = None
    verdict: Verdict = said.verdict if said else "no_full_text"
    explanation = said.explanation if said else NO_TEXT
    if said and source:
        at = find(source.pages, said.quote or "") if verdict != "not_supported" else None
        if at:
            passage = new_id()
            db.add(
                Passage(
                    id=passage,
                    project_id=project,
                    reference_id=spot.reference,
                    passage=(said.quote or "").strip(),
                    page=str(at[0]) if at[0] else None,
                    read_from=source.read_from,
                    created_by=user,
                )
            )
            db.flush()
        if verdict == "not_supported" and source.read_from == "abstract":
            explanation += " Only the abstract was read, so the whole source may still say it."
        elif not source.whole:
            explanation += " The source is long, so only the pages nearest to your claim were read."
    db.add(
        ClaimCheck(
            id=new_id(),
            project_id=project,
            citation_id=citation,
            claim_text=spot.claim,
            passage_id=passage,
            file_id=source.file if source else None,
            verdict=verdict,
            explanation=explanation,
            created_by=user,
        )
    )
    db.flush()
