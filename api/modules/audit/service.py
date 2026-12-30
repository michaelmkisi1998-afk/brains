"""Recon: finds the weak points of a document, and prepares a whole solution for one of them.

queued/running: a job reads the parts of the study, then checks one area after another
succeeded:      all areas are done
failed:         it stopped, and says why. What was found until then is kept.

What the AI says is compared with the text first. A place, a quotation or a number that is not in
the document is not shown to anyone.
"""

import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ai import budget
from ai.gateway import AiUnavailable, Asked, For, Piece, Task
from core import jobs, switches
from core.activity import write_down
from core.database import new_id, transaction
from core.models import Job
from core.problems import Problem, not_found
from modules.audit import rules, tasks
from modules.audit.models import Audit, Issue, IssueComponent
from modules.audit.rules import cited as cited
from modules.audit.rules import faults as faults
from modules.audit.rules import numbers as numbers
from modules.audit.schemas import (
    AuditShown,
    Finding,
    IssueShown,
    Recheck,
    Recon,
    Solution,
    WeakPoint,
    WeakPoints,
)
from modules.documents import service as documents
from modules.research import service as research
from modules.research.schemas import ComponentShown, FoundParts
from modules.rule_pack import service as rule_pack
from modules.solutions import service as solutions
from modules.solutions.schemas import NewChange, Prepared

log = logging.getLogger(__name__)

ORDER = ("critical", "major", "moderate", "minor")
STOPPED = "The check stopped several times. What it found until then is kept. Try again."
KINDS = {
    "proposal": "a research proposal: the study has not been done yet",
    "dissertation": "a finished dissertation",
    "chapter_set": "some chapters of a dissertation, so other chapters may be missing on purpose",
    "manuscript": "a manuscript for a journal",
    "other": "a research document",
}
MOST_FOR_A_SOLUTION = 150_000
"""Letters of the document that go with a question about one weak point."""


@dataclass(frozen=True)
class Text:
    """One section as the AI gets it."""

    id: UUID
    version: UUID | None
    heading: str
    level: int
    blocks: list[Any]
    page: int | None

    @property
    def body(self) -> str:
        return documents.numbered(documents.blocks_of(self.blocks))

    def page_of(self, paragraph: int | None) -> int | None:
        """The page in the file that was uploaded. Later pages move, so an export says it again."""
        until = self.blocks[: paragraph or 1]
        return next((b["page"] for b in reversed(until) if b.get("page")), self.page)


def _name(text: Text) -> str:
    return text.heading or "The first pages"


def pieces(texts: Sequence[Text], parts: Sequence[ComponentShown]) -> list[Piece]:
    out = [Piece("section", t.id, _name(t), t.body) for t in texts]
    return out + [Piece("component", p.id, p.kind, p.content) for p in parts]


def saved_texts(db: Session, project: UUID, document: UUID, version: UUID) -> list[Text]:
    inside = documents.version(db, project, document, version)[1]
    now = documents.find_sections(db, project, [v.section_id for v in inside])
    return [
        Text(
            v.section_id,
            v.id,
            v.heading,
            v.level,
            v.content,
            now[v.section_id].source_page if v.section_id in now else None,
        )
        for v in inside
    ]


def current_texts(db: Session, project: UUID, document: UUID) -> list[Text]:
    return [
        Text(s.id, s.current_version_id, s.heading, s.level, s.draft_content, s.source_page)
        for s in documents.sections(db, project, document)
    ]


# Starting and showing


def _checking(id: UUID) -> str:
    return f"audit:{id}"


def _newest(db: Session, project: UUID, document: UUID, *, lock: bool = False) -> Audit | None:
    versions = [v.id for v in documents.versions(db, project, document)]
    query = select(Audit).where(Audit.project_id == project)
    query = query.where(Audit.document_version_id.in_(versions))
    query = query.order_by(Audit.id.desc()).limit(1)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    return db.scalar(query)


def start(db: Session, project: UUID, user: UUID, document: UUID) -> Audit:
    """Checks a saved copy, so that the researcher can go on writing. Asked twice, starts once."""
    switches.need(db, "ai")
    version, _ = documents.snapshot(db, project, user, document, "Before a research check")
    last = _newest(db, project, document, lock=True)
    if last and last.status in ("queued", "running"):
        return last
    budget.may_start(db, user)
    audit = Audit(
        id=new_id(),
        project_id=project,
        document_version_id=version.id,
        prompt_version=tasks.VERSION,
        summary={"done": [], "document": str(document)},
        created_by=user,
    )
    db.add(audit)
    db.flush()
    data = {"audit": str(audit.id)}
    name = _checking(audit.id)
    audit.job_id = jobs.start(db, "audit", data, user=user, project=project, dedupe=name)
    db.flush()
    db.refresh(audit)
    write_down(db, "audit.asked", actor=user, project=project, target=("audit", audit.id))
    return audit


def _steps(kind: str) -> list[tuple[str, str]]:
    """A proposal has no results yet."""
    return tasks.AREAS[:-1] if kind == "proposal" else tasks.AREAS


def newest_finished(db: Session, project: UUID, document: UUID) -> UUID | None:
    audit = _newest(db, project, document)
    return audit.id if audit and audit.status == "succeeded" else None


def show(db: Session, project: UUID, document: UUID) -> Recon:
    found = documents.show(db, project, document)
    audit = _newest(db, project, document)
    if audit and audit.status in ("queued", "running") and not jobs.look(db, _checking(audit.id)):
        audit = _newest(db, project, document, lock=True)
        if audit and audit.status in ("queued", "running"):
            audit.status, audit.summary = "failed", {**audit.summary, "error": STOPPED}
            db.flush()
            db.refresh(audit)
    shown = None
    if audit:
        version = documents.version(db, project, document, audit.document_version_id)[0]
        now = documents.current(db, project, document)
        done, areas = audit.summary.get("done", []), [name for name, _ in _steps(found.kind)]
        left = [a for a in areas if a not in done]
        shown = AuditShown.model_validate(
            {
                "id": audit.id,
                "status": audit.status,
                "version_id": version.id,
                "version": version.number,
                "created_at": audit.created_at,
                "done": len(done),
                "steps": len(areas) + 1,
                "now": (left[0] if "parts" in done and left else "the parts of the study")
                if audit.status == "running"
                else None,
                "error": audit.summary.get("error"),
                "changed_since": not now or now.id != version.id,
            }
        )
    return Recon(audit=shown, issues=issues(db, project, document, audit.id if audit else None))


def issues(db: Session, project: UUID, document: UUID, audit: UUID | None) -> list[IssueShown]:
    """The weak points of the newest check and of the examiner, and all that were ever resolved."""
    here = {s.id: s for s in documents.sections(db, project, document)}
    versions = [v.id for v in documents.versions(db, project, document)]
    checks = select(Audit.id).where(
        Audit.project_id == project, Audit.document_version_id.in_(versions)
    )
    query = select(Issue).where(Issue.project_id == project)
    query = query.where(Issue.audit_id.in_(checks))
    query = query.where((Issue.audit_id == audit) | (Issue.status == "resolved"))
    rows = list(db.scalars(query))
    touched: dict[UUID, list[UUID]] = {}
    links = select(IssueComponent).where(IssueComponent.project_id == project)
    for link in db.scalars(links.where(IssueComponent.issue_id.in_([r.id for r in rows]))):
        touched.setdefault(link.issue_id, []).append(link.component_id)
    rows.sort(key=lambda r: (ORDER.index(r.severity), r.number))
    out: list[IssueShown] = []
    for row in rows:
        shown = IssueShown.model_validate(row)
        section = here.get(row.section_id) if row.section_id else None
        shown.section_name = (section.heading or "The first pages") if section else None
        shown.component_ids = touched.get(row.id, [])
        out.append(shown)
    return out


def find_issue(db: Session, project: UUID, id: UUID, *, lock: bool = False) -> Issue:
    query = select(Issue).where(Issue.project_id == project, Issue.id == id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    if found := db.scalar(query):
        return found
    raise not_found()


def resolved(db: Session, project: UUID, ids: Sequence[UUID]) -> set[UUID]:
    query = select(Issue.id).where(Issue.project_id == project, Issue.id.in_(ids))
    return set(db.scalars(query.where(Issue.status == "resolved")))


def settle(db: Session, project: UUID, user: UUID, id: UUID, *, resolved: bool) -> None:
    """Only the researcher says that a weak point is resolved."""
    issue = find_issue(db, project, id, lock=True)
    if (issue.status == "resolved") == resolved:
        return
    issue.status = "resolved" if resolved else "open"
    issue.resolved_by = user if resolved else None
    issue.resolved_at = datetime.now(UTC) if resolved else None
    db.flush()
    action = "issue.resolved" if resolved else "issue.reopened"
    write_down(db, action, actor=user, project=project, target=("issue", id))


# The check itself


def _update(project: UUID, id: UUID, change: Callable[[Session, Audit], None]) -> bool:
    """False if the check is over, such as after the researcher's account was closed."""
    with transaction(project=project) as db:
        query = select(Audit).where(Audit.project_id == project, Audit.id == id)
        audit = db.scalar(query.with_for_update())
        if not audit or audit.status not in ("queued", "running"):
            return False
        change(db, audit)
        return True


def _fail(project: UUID, id: UUID, why: str) -> None:
    def change(_: Session, audit: Audit) -> None:
        audit.status, audit.summary = "failed", {**audit.summary, "error": why}

    _update(project, id, change)


@jobs.handles("audit", "slow")
def _run(job: Job) -> None:
    """Safe to run twice: each area is saved once, and a second try goes on from there."""
    if not job.project_id or not job.user_id:
        raise jobs.CannotFinish("This job names no project.")
    project, id = job.project_id, UUID(job.input["audit"])
    try:
        _check(job, project, job.user_id, id)
    except AiUnavailable as error:
        _fail(project, id, str(error))
    except Exception:
        if job.attempts >= job.max_attempts:
            _fail(project, id, STOPPED)
        raise


def _check(job: Job, project: UUID, user: UUID, id: UUID) -> None:
    def begin(_: Session, audit: Audit) -> None:
        audit.status = "running"

    if not _update(project, id, begin):
        return
    who = For(project, user, job.id)
    with transaction(project=project) as db:
        audit = db.scalars(select(Audit).where(Audit.project_id == project, Audit.id == id)).one()
        document, version = UUID(audit.summary["document"]), audit.document_version_id
        done: list[str] = list(audit.summary["done"])
        texts = saved_texts(db, project, document, version)
        found = documents.show(db, project, document).kind
        kind = "proposal" if found == "proposal" else "dissertation"
        limits = {r.key: r.value for r in rule_pack.show(db, project, kind).rules}
        settled = _settled(db, project, document)
    if not any(t.blocks for t in texts):
        return _fail(project, id, "This document is empty. Write something first.")
    if "parts" not in done:
        exact = _exact(texts, limits.get("abstract_words"))
        parts = _read_parts(db_project=project, who=who, texts=texts)

        def keep(db: Session, audit: Audit) -> None:
            if "parts" in audit.summary["done"]:
                return  # Another worker had this job too, and was first.
            research.keep_found(db, project, user, parts)
            _save(db, audit, texts, exact)
            audit.summary = {**audit.summary, "done": [*audit.summary["done"], "parts"]}

        if not _update(project, id, keep):
            return
    with transaction(project=project) as db:
        study = research.every(db, project)
    asked = Asked(who, [*pieces(texts, study), *settled])
    here = {str(t.id): (f"{t.heading}\n{t.body}", len(t.blocks)) for t in texts}
    known = {str(p.id) for p in study}
    for area, about in _steps(found):
        if area in done:
            continue
        points = _ask_area(asked, about, KINDS[found], bool(settled), here, known)

        def keep_area(
            db: Session, audit: Audit, area: str = area, points: list[Finding] = points
        ) -> None:
            if area in audit.summary["done"]:
                return
            _save(db, audit, texts, points)
            audit.summary = {**audit.summary, "done": [*audit.summary["done"], area]}

        if not _update(project, id, keep_area):
            return

    def finish(db: Session, audit: Audit) -> None:
        audit.status = "succeeded"
        target = ("audit", id)
        write_down(db, "audit.done", actor=None, kind="system", project=project, target=target)

    _update(project, id, finish)


def _settled(db: Session, project: UUID, document: UUID) -> list[Piece]:
    return [
        Piece("issue", i.id, tasks.SETTLED_TITLE, i.title)
        for i in issues(db, project, document, None)[:60]
    ]


def _read_parts(*, db_project: UUID, who: For, texts: Sequence[Text]) -> FoundParts:
    with transaction(project=db_project) as db:
        known = research.every(db, db_project)
    by_id = {str(t.id): f"{t.heading}\n{t.body}" for t in texts}
    tries = 0

    def bad(found: FoundParts) -> list[str]:
        out: list[str] = []
        for part in found.parts:
            text = by_id.get(part.section_id)
            if text is None:
                out.append(f"{part.key} names a section_id that is not in the material")
            elif rules.plain(part.quote).strip(' ".') not in rules.plain(text):
                out.append(f"{part.key} has a quote that is not word for word in that section")
        return out

    def check(found: FoundParts) -> list[str]:
        nonlocal tries
        tries += 1
        return bad(found) if tries == 1 else []

    asked = Asked(who, pieces(texts, known))
    found = asked.ask(tasks.READ, tasks.READ_QUESTION, check)
    # After a second try, what still cannot be found in the text is left out.
    good = [p for p in found.parts if not bad(FoundParts(parts=[p], links=[], sections=[]))]
    places = [s for s in found.sections if s.section_id in by_id]
    return FoundParts(parts=good, links=found.links, sections=places)


def _ask_area(
    asked: Asked,
    about: str,
    what: str,
    settled: bool,
    here: dict[str, tuple[str, int]],
    known: set[str],
) -> list[Finding]:
    tries = 0

    def check(found: WeakPoints) -> list[str]:
        nonlocal tries
        tries += 1
        if tries > 1:
            return []
        return [f for point in found.weak_points for f in rules.faults(point, here, known)]

    question = tasks.AUDIT_QUESTION.format(
        what=what, area=about, settled=tasks.SETTLED if settled else ""
    )
    found = asked.ask(tasks.AUDIT, question, check)
    good = [p for p in found.weak_points if not rules.faults(p, here, known)]
    if dropped := len(found.weak_points) - len(good):
        log.warning("Left out %s weak points that do not match the text", dropped)
    return [finding(p, here) for p in good]


def finding(point: WeakPoint, here: Mapping[str, tuple[str, int]]) -> Finding:
    paragraph = point.paragraph
    if point.section_id and point.quote:
        # The quotation is exact, so it says the place better than a counted number.
        wanted = rules.plain(point.quote).strip(' ".')
        lines = here[point.section_id][0].split("\n[")[1:]
        at = [n for n, line in enumerate(lines, 1) if wanted in rules.plain(line)]
        paragraph = paragraph if paragraph in at else at[0] if at else None
    return Finding(
        **point.model_dump(exclude={"section_id", "paragraph", "component_ids", "quote"}),
        section_id=UUID(point.section_id) if point.section_id else None,
        paragraph=paragraph,
        component_ids=[UUID(c) for c in point.component_ids],
    )


def _exact(texts: Sequence[Text], abstract_words: int | None) -> list[Finding]:
    sections = [(t.heading, t.level, t.blocks) for t in texts]
    listed = rules.lines_of(sections)
    inside = set(listed)
    body = "\n".join(t.body for t in texts if not rules.REFERENCES.match(t.heading))
    body = "\n".join(line for line in body.split("\n") if line.split("] ", 1)[-1] not in inside)
    out = rules.check_references(body, listed)
    for t in texts:
        if rules.ABSTRACT.match(t.heading):
            count = len(documents.words(documents.blocks_of(t.blocks)).split())
            for one in rules.check_abstract(count, abstract_words):
                out.append(one.model_copy(update={"section_id": t.id}))
    return out


def _save(db: Session, audit: Audit, texts: Sequence[Text], found: Sequence[Finding]) -> None:
    keep_issues(db, audit.project_id, audit.id, texts, found)


def keep_issues(
    db: Session, project: UUID, audit: UUID | None, texts: Sequence[Text], found: Sequence[Finding]
) -> list[UUID]:
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(f"issues:{project}", 0))))
    last = db.scalar(select(func.max(Issue.number)).where(Issue.project_id == project)) or 0
    here = {t.id: t for t in texts}
    made: list[UUID] = []
    for n, one in enumerate(found, last + 1):
        place = here.get(one.section_id) if one.section_id else None
        issue = Issue(
            id=new_id(),
            project_id=project,
            audit_id=audit,
            number=n,
            **one.model_dump(exclude={"section_id", "component_ids"}),
            section_id=one.section_id,
            section_version_id=place.version if place else None,
            page=place.page_of(one.paragraph) if place else None,
        )
        db.add(issue)
        db.flush()
        for component in dict.fromkeys(one.component_ids):
            db.add(IssueComponent(project_id=project, issue_id=issue.id, component_id=component))
        made.append(issue.id)
    db.flush()
    return made


# Solutions


def solve(db: Session, project: UUID, user: UUID, id: UUID) -> UUID:
    """Prepares a solution. The same one if it is being made, or waits for a decision."""
    switches.need(db, "ai")
    issue = find_issue(db, project, id, lock=True)
    if issue.status == "resolved":
        raise Problem(409, "already_resolved", "This weak point is resolved")
    for line in solutions.every(db, project, issue=id):
        if line.status in ("preparing", "ready"):
            return line.id
    budget.may_start(db, user)
    try:
        document = _document_of(db, project, issue)
    except jobs.CannotFinish as error:
        raise Problem(409, "target_gone", "This part is not there any more", str(error)) from None
    made = solutions.start(db, project, user, "text_fix", issue.title, issue=id)
    data = {"solution": str(made.id), "issue": str(id), "document": str(document)}
    name = f"solution:{made.id}"
    made.job_id = jobs.start(db, "issue_solution", data, user=user, project=project, dedupe=name)
    db.flush()
    return made.id


def _described(issue: Issue) -> tuple[str, Piece]:
    """Where it is, for the question. Its words came from a document, so they are material."""
    where = f"Section: {issue.section_id or 'missing'}, paragraph: {issue.paragraph or 'not one'}"
    words = (
        f"Weak point: {issue.title}\nWhat is wrong: {issue.explanation}\n"
        f"Why it matters: {issue.why_it_matters}\nAdvice: {issue.recommendation}"
    )
    return f"It is the issue {issue.id}. {where}", Piece("issue", issue.id, "Weak point", words)


def _document_of(db: Session, project: UUID, issue: Issue) -> UUID:
    if issue.section_id:
        found = documents.find_sections(db, project, [issue.section_id])
        if issue.section_id in found:
            return found[issue.section_id].document_id
    if issue.audit_id:
        query = select(Audit).where(Audit.project_id == project, Audit.id == issue.audit_id)
        return UUID(db.scalars(query).one().summary["document"])
    raise jobs.CannotFinish("The section of this weak point is not there any more.")


@jobs.handles("issue_solution", "slow")
def _solve(job: Job) -> None:
    if not job.project_id or not job.user_id:
        raise jobs.CannotFinish("This job names no project.")
    project, id = job.project_id, UUID(job.input["solution"])
    with transaction(project=project) as db:
        if not solutions.is_preparing(db, project, id):
            return
        issue = find_issue(db, project, UUID(job.input["issue"]))
        document = _document_of(db, project, issue)
        about = _described(issue)
        first = {issue.section_id} if issue.section_id else set[UUID]()
        touched = _touched(db, project, issue.id)
        refused = solutions.turned_down(db, project, issue=issue.id)
    who = For(project, job.user_id, job.id)
    prepared, _ = work_out(who, document, *about, first, touched, refused, tasks.SOLVE)
    with transaction(project=project) as db:
        solutions.fill(db, project, id, prepared)


def _touched(db: Session, project: UUID, issue: UUID) -> set[UUID]:
    query = select(IssueComponent.component_id).where(IssueComponent.project_id == project)
    return set(db.scalars(query.where(IssueComponent.issue_id == issue)))


def work_out[S: Solution](
    who: For,
    document: UUID,
    problem: str,
    stated: Piece,
    sections: set[UUID],
    parts: set[UUID],
    refused: Sequence[tuple[str, str]],
    task: Task[S],
    *,
    may_change_nothing: bool = False,
) -> tuple[Prepared, S]:
    """Asks for a whole solution and checks it against the document. Saves nothing. `stated` is
    the weak point or comment in its own words."""
    project = who.project
    with transaction(project=project) as db:
        study = research.every(db, project)
        texts = current_texts(db, project, document)
    chosen = _nearest(texts, study, sections, parts)
    by_id = {str(t.id): t for t in chosen}
    known = {str(p.id): p for p in study}
    everything = "\n".join(f"{t.heading}\n{t.body}" for t in texts)
    listed = rules.lines_of([(t.heading, t.level, t.blocks) for t in texts])

    def build(answer: Solution) -> list[NewChange]:
        out: list[NewChange] = []
        for one in answer.sections:
            if one.section_id not in by_id:
                raise ValueError("A section_id is not in the material")
            text = by_id[one.section_id]
            blocks = documents.apply_edits(documents.blocks_of(text.blocks), one.edits)
            head = {"heading": text.heading, "level": text.level}
            before = head | {"blocks": text.blocks}
            after = head | {"blocks": [b.model_dump(mode="json") for b in blocks]}
            if after != before:
                kind = {"target_kind": "section", "target_id": text.id}
                out.append(NewChange.model_validate({**kind, "before": before, "after": after}))
        for part in answer.parts:
            if part.component_id not in known:
                raise ValueError("A component_id is not in the material")
            old = known[part.component_id]
            if part.content.strip() and part.content.strip() != old.content:
                before = {"content": old.content, "details": old.details}
                after = before | {"content": part.content.strip()}
                kind = {"target_kind": "component", "target_id": old.id}
                out.append(NewChange.model_validate({**kind, "before": before, "after": after}))
        return out

    def check(answer: S) -> list[str]:
        ids = [s.section_id for s in answer.sections] + [p.component_id for p in answer.parts]
        if len(ids) != len(set(ids)):
            return ["List each section and each component only once"]
        try:
            changes = build(answer)
        except ValueError as error:
            return [str(error)]
        out: list[str] = []
        if not changes and not may_change_nothing:
            out.append("The solution must change something")
        words = _new_words(answer)
        in_text = set(rules.cited(words)) - set(rules.cited(everything))
        if in_text and (made_up := rules.unlisted(words, listed)):
            out.append(f"These sources are not in the material: {', '.join(made_up)}")
        return out

    # An earlier answer may repeat what stood in the document, so it is material too.
    earlier = "\n".join(f"{n}. {what}" for n, (what, _) in enumerate(refused, 1))
    old = [Piece("issue", new_id(), tasks.EARLIER_TITLE, earlier)] if refused else []
    asked = Asked(who, [*pieces(chosen, study), stated, *old])
    lines = "\n".join(f"  - Number {n}: {why}" for n, (_, why) in enumerate(refused, 1) if why)
    question = tasks.SOLVE_QUESTION.format(
        problem=problem,
        turned_down=tasks.TURNED_DOWN.format(lines=lines) if refused else "",
    )
    answer = asked.ask(task, question, check)
    weakness = answer.remaining_weakness or ""
    if unsure := rules.new_numbers(_new_words(answer), everything):
        weakness += f" Check these numbers, which are not in your document: {', '.join(unsure)}."
    prepared = Prepared(
        solution=answer.solution,
        rationale=answer.rationale,
        remaining_weakness=weakness.strip() or None,
        alternatives=answer.alternatives[:3],
        changes=build(answer),
    )
    return prepared, answer


def _new_words(answer: Solution) -> str:
    new = [e.text for s in answer.sections for e in s.edits] + [p.content for p in answer.parts]
    return "\n".join(new)


def _nearest(
    texts: Sequence[Text],
    study: Sequence[ComponentShown],
    sections: set[UUID],
    parts: set[UUID],
) -> list[Text]:
    """What the question needs first, then the rest of the document while there is room."""
    also = {s for p in study if p.id in parts for s in p.section_ids}
    stated = {
        s for p in study if p.kind in ("title", "objective", "question") for s in p.section_ids
    }
    at = [n for n, t in enumerate(texts) if t.id in sections]

    def far(n: int) -> tuple[int, int]:
        id = texts[n].id
        group = 0 if id in sections else 1 if id in also else 2 if id in stated else 3
        return group, min((abs(n - a) for a in at), default=n)

    chosen: set[int] = set()
    room = MOST_FOR_A_SOLUTION
    for n in sorted(range(len(texts)), key=far):
        room -= len(texts[n].body)
        if room < 0 and chosen:
            break
        chosen.add(n)
    return [t for n, t in enumerate(texts) if n in chosen]


# After a solution


def _look_again(db: Session, project: UUID, user: UUID, issue: UUID) -> None:
    """Not needed for the approval itself, so a stopped AI does not stand in its way."""
    row = find_issue(db, project, issue, lock=True)
    if not switches.now(db).ai or (row.audit_id is None and row.section_id is None):
        row.recheck = None
        return
    # The text may change again before this look is over, and then only the newest look counts.
    turn = str(new_id())
    row.recheck = Recheck(status="checking").model_dump() | {"turn": turn}
    data = {"issue": str(issue), "turn": turn}
    jobs.start(db, "issue_recheck", data, user=user, project=project, dedupe=f"recheck:{turn}")


solutions.after_each(_look_again)


@jobs.handles("issue_recheck", "slow")
def _recheck(job: Job) -> None:
    if not job.project_id or not job.user_id:
        raise jobs.CannotFinish("This job names no project.")
    project, id = job.project_id, UUID(job.input["issue"])
    with transaction(project=project) as db:
        issue = find_issue(db, project, id)
        document = _document_of(db, project, issue)
        study, texts = research.every(db, project), current_texts(db, project, document)
        first = {issue.section_id} if issue.section_id else set[UUID]()
        chosen = _nearest(texts, study, first, _touched(db, project, id))
        about, stated = _described(issue)
    try:
        who = For(project, job.user_id, job.id)
        asked = Asked(who, [*pieces(chosen, study), stated])
        verdict = asked.ask(tasks.RECHECK, tasks.RECHECK_QUESTION.format(problem=about))
        result = Recheck(status="done", gone=verdict.gone, why=verdict.why)
    except AiUnavailable as error:
        result = Recheck(status="failed", why=str(error))
    except Exception:
        if job.attempts < job.max_attempts:
            raise
        result = Recheck(status="failed", why="BRAINS could not look again just now.")
    with transaction(project=project) as db:
        here = (Issue.project_id == project, Issue.id == id)
        here += (Issue.recheck["turn"].astext == job.input["turn"],)
        db.execute(update(Issue).where(*here).values(recheck=result.model_dump()))
