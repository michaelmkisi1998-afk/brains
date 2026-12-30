"""Drafts of Chapters One to Three. A draft is only a solution to look at: nothing is written into
the text until the researcher approves it.

Sources go in by their ID, so the AI cannot cite a work that is not in the library. Numbers and
quotations that the material does not have send the draft back.
"""

import re
from collections.abc import Callable, Sequence
from uuid import UUID

from sqlalchemy.orm import Session

from ai import budget
from ai.gateway import Asked, For, Piece, Task
from core import jobs, switches
from core.database import new_id, transaction
from core.models import Job
from core.problems import Problem, not_found
from modules.analysis import service as analysis
from modules.audit import service as audit
from modules.documents import service as documents
from modules.documents.schemas import Cite, CitedSource, Paragraph, Run
from modules.references import service as references
from modules.references.service import ReferenceShown, Style
from modules.reports.parts import FUTURE, PARTS, PAST, QUESTION, VERSION
from modules.reports.schemas import AskedFor, Drafted, DraftPartShown
from modules.research import service as research
from modules.research.schemas import ComponentShown
from modules.solutions import service as solutions
from modules.solutions.schemas import NewChange, Prepared

DRAFT = Task("draft", VERSION, Drafted, most_tokens=16_000)
REAL = ("verified", "user_provided")
MOST_SOURCES = 60
ORDER = {"global": 0, "africa": 1, "east_africa": 2, "tanzania": 3}
MARK = re.compile(r"\[\[(ref|name):([^\[\]]+)\]\]")
WORDS = {
    "title": "a title",
    "objective": "a confirmed specific objective",
    "design": "a research design",
    "theoretical_framework": "a theory",
    "variable": "its variables",
    "study_area": "a study area",
    "population": "a population",
    "sampling": "how people are chosen",
    "collection_method": "how the data are collected",
}
MOST_OWN = 80_000
"""Letters of the researcher's own text that go along."""


# Whether a part can be drafted


def _has(db: Session, project: UUID, study: Sequence[ComponentShown]) -> set[str]:
    out = {p.kind for p in study if p.status == "confirmed" and p.kind != "objective"}
    if any(_specific(p) for p in study):
        out.add("objective")
    if analysis.locked(db, project):
        out.add("locked analysis plan")
    if analysis.newest_size(db, project):
        out.add("sample size calculation")
    return set(out)


def _specific(part: ComponentShown) -> bool:
    return (
        part.kind == "objective"
        and part.status == "confirmed"
        and part.details["scope"] == "specific"
    )


def every_part(db: Session, project: UUID) -> list[DraftPartShown]:
    here = _has(db, project, research.every(db, project))
    real = any(r.verification in REAL for r in references.every(db, project).items)
    out: list[DraftPartShown] = []
    for key, part in PARTS.items():
        needs = [WORDS.get(n, f"a {n}") for n in part.needs if n not in here]
        if part.sources and not real:
            needs.append("a source in your library that is real")
        shown = {"key": key, "name": part.name, "ready": not needs, "needs": needs}
        out.append(DraftPartShown.model_validate(shown))
    return out


def _not_ready(needs: Sequence[str]) -> Problem:
    return Problem(
        409,
        "not_ready",
        "This part cannot be drafted yet",
        f"The study still needs {', and '.join(needs)}. BRAINS does not make these up.",
        "Add that first.",
    )


# Asking for a draft


def start(
    db: Session, project: UUID, user: UUID, document: UUID, section: UUID, body: AskedFor
) -> UUID:
    """The same draft if it waits for a decision or is being written."""
    switches.need(db, "ai")
    documents.section(db, project, document, section)
    part = PARTS[body.part]
    if needs := next(p.needs for p in every_part(db, project) if p.key == body.part):
        raise _not_ready(needs)
    name = part.name
    if body.part == "empirical_review":
        study = {p.id: p for p in research.every(db, project) if _specific(p)}
        if not body.objective_id or body.objective_id not in study:
            raise not_found()
        shelf = references.every(db, project).items
        if not any(body.objective_id in r.objective_ids and r.verification in REAL for r in shelf):
            raise _not_ready(["a real source that you linked to this objective"])
        name = f"{name}: {study[body.objective_id].content}"
    waiting = f"draft:{section}"
    if jobs.look(db, waiting) and (job := jobs.newest(db, waiting)):
        return UUID(job.input["solution"])
    budget.may_start(db, user)
    made = solutions.start(db, project, user, "draft", f"Draft: {name}"[:1000], asked=body.note)
    data = {"solution": str(made.id), "document": str(document), "section": str(section)}
    data["asked"] = body.model_dump_json(exclude={"note"})
    made.job_id = jobs.start(db, "draft", data, user=user, project=project, dedupe=waiting)
    db.flush()
    return made.id


# Writing it


@jobs.handles("draft", "slow")
def _draft(job: Job) -> None:
    if not job.project_id or not job.user_id:
        raise jobs.CannotFinish("This job names no project.")
    project, document = job.project_id, UUID(job.input["document"])
    section, body = UUID(job.input["section"]), AskedFor.model_validate_json(job.input["asked"])
    part = PARTS[body.part]
    with transaction(project=project) as db:
        if not solutions.is_preparing(db, project, UUID(job.input["solution"])):
            return
        note = solutions.asked(db, project, UUID(job.input["solution"]))
        study = [p for p in research.every(db, project) if p.status == "confirmed"]
        texts = audit.current_texts(db, project, document)
        kind = documents.show(db, project, document).kind
        shelf = _shelf(references.every(db, project).items, body.objective_id)
        known = references.library(db, project)
        rules = "proposal" if kind == "proposal" else "dissertation"
        style: Style = references.style_of(db, project, rules)
        extra = _figures(db, project)
    target = next((t for t in texts if t.id == section), None)
    if not target:
        raise jobs.CannotFinish("This section was removed.")
    own, room = [target], MOST_OWN
    for text in texts:
        room -= len(text.body)
        if text.id != section and room > 0:
            own.append(text)
    pieces = [*audit.pieces(own, study), *extra]
    if note:
        pieces.append(Piece("comment", new_id(), "What the researcher asks for", note))
    stated = "\n".join(p.text for p in pieces)
    said = {r.id: _about(r) for r in shelf}
    pieces += [Piece("source", id, "A source", text) for id, text in said.items()]
    aim = next((p for p in study if p.id == body.objective_id), None)
    more = f"\nThe objective is {aim.id}: {aim.content}\n" if aim else ""
    question = QUESTION.format(
        kind=kind.replace("_", " "),
        name=part.name,
        guidance=part.guidance,
        more=more,
        tense=FUTURE if kind == "proposal" else PAST,
    )
    who = For(project, job.user_id, job.id)
    answer = Asked(who, pieces).ask(DRAFT, question, lambda a: faults(a.paragraphs, stated, said))
    old = documents.blocks_of(target.blocks)
    order = [
        s.reference_id
        for t in texts
        for cite in references.cites(documents.blocks_of(t.blocks))
        for s in cite.sources
    ]

    def look(cite: Cite, seen: Sequence[UUID]) -> list[Run]:
        return references.as_runs(references.book(style, known, [*order, *seen]), cite)

    new = [linked(p, look) for p in answer.paragraphs]
    blocks = [*old, *new] if body.keep else new
    head = {"heading": target.heading, "level": target.level}
    before = head | {"blocks": target.blocks}
    after = head | {"blocks": [b.model_dump(mode="json") for b in blocks]}
    change = NewChange(target_kind="section", target_id=section, before=before, after=after)
    prepared = Prepared(
        solution=f"A draft of {len(answer.paragraphs)} paragraphs. Read every line, and change "
        "what is not how you would say it.",
        rationale="It stands only on your study and the sources in your library.",
        remaining_weakness=" ".join([*answer.missing[:10], *_thin(shelf, body)]) or None,
        changes=[change],
    )
    with transaction(project=project) as db:
        solutions.fill(db, project, UUID(job.input["solution"]), prepared)


def _shelf(items: Sequence[ReferenceShown], objective: UUID | None) -> list[ReferenceShown]:
    """Only sources that are real. Those of the objective, or all, from the world to Tanzania."""
    real = [r for r in items if r.verification in REAL and not r.retracted]
    mine = [r for r in real if objective is None or objective in r.objective_ids]
    mine.sort(key=lambda r: r.abstract is None)  # With no abstract, there is little to stand on.
    return sorted(mine[:MOST_SOURCES], key=lambda r: ORDER.get(r.region or "", 0))


def _about(source: ReferenceShown) -> str:
    d = source.details
    people = ", ".join(a.whole for a in (d.authors or d.editors)[:6])
    where = {"east_africa": "East Africa", "global": "the world"}.get(
        source.region or "", (source.region or "not known").title()
    )
    return (
        f"{people} ({d.year or 'no year'}). {d.title}. {d.venue}\nWhere: {where}\n"
        f"Abstract: {source.abstract or 'BRAINS has not read any of it, so use it for nothing.'}"
    )


def _thin(shelf: Sequence[ReferenceShown], body: AskedFor) -> list[str]:
    if body.part != "empirical_review":
        return []
    regions = {r.region for r in shelf}
    out: list[str] = []
    if "tanzania" not in regions:
        out.append("No source from Tanzania is linked to this objective.")
    if not regions & {"africa", "east_africa"}:
        out.append("No source from the rest of Africa is linked to this objective.")
    return out


def _figures(db: Session, project: UUID) -> list[Piece]:
    out: list[Piece] = []
    if size := analysis.newest_size(db, project):
        made = size.calculation
        lines = [f"Formula: {made.formula}", f"Where the expected value comes from: {size.source}"]
        lines += [f"{i.name} = {i.value:g} ({i.meaning}). {i.reason}" for i in made.inputs]
        lines += [f"{s.what}: {s.working} = {s.result:.6g}" for s in made.steps]
        lines += [f"{g.name}: {g.people} people" for g in made.groups]
        lines.append(f"In all: {made.total} people")
        out.append(Piece("component", size.id, "The sample size calculation", "\n".join(lines)))
    if plan := analysis.locked(db, project):
        names = {p.id: p.content for p in research.every(db, project)}
        lines = [f"Significance level: {plan.significance_level:g}"]
        lines.append(f"Missing answers: {plan.missing_data_approach or 'not stated'}")
        for step in plan.steps:
            used = ", ".join(f"{v.name} ({v.role})" for v in step.variables)
            lines.append(
                f'For the objective "{names.get(step.objective_id, "")}": {step.method_name}'
                f"{f', or {step.backup_name} if it does not fit' if step.backup_name else ''}. "
                f"Variables: {used}. Why: {step.rationale} Assumes: {'; '.join(step.assumptions)}"
            )
        out.append(Piece("component", plan.id, "The locked analysis plan", "\n".join(lines)))
    return out


# Checking and linking an answer

_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"'\u201c\[])")
_QUOTED = re.compile('["\u201c]([^"\u201c\u201d]+)["\u201d]')


def _ids(inside: str) -> list[str]:
    return [one.strip().removeprefix("ref:").removeprefix("name:") for one in inside.split(";")]


def _even(text: str) -> str:
    return " ".join(re.sub("[\u2018\u2019]", "'", text).lower().split())


def faults(paragraphs: Sequence[str], stated: str, sources: dict[UUID, str]) -> list[str]:
    """`stated` is what the study itself says, and `sources` what BRAINS has read of each one."""
    known = {str(id): text for id, text in sources.items()}
    out: list[str] = [] if any(p.strip() for p in paragraphs) else ["The draft is empty"]
    own = audit.numbers(stated)
    for paragraph in paragraphs:
        for sentence in _SENTENCE.split(paragraph):
            ids = [i for _, inside in MARK.findall(sentence) for i in _ids(inside)]
            if wrong := [i for i in ids if i not in known]:
                out.append(f"These sources are not in the material: {', '.join(wrong)}")
            if len(set(ids)) < len(ids):
                out.append(f"One source is cited twice in this sentence: {sentence[:120]}")
            words = MARK.sub("", sentence)
            if "[[" in words or "]]" in words:
                out.append(f"A source is not written as [[ref:ID]]: {sentence[:120]}")
            if typed := audit.cited(words):
                out.append(f"Cite {typed[0][0]} by the ID of the source, not by name and year")
            here = own.union(*(audit.numbers(known[i]) for i in ids if i in known))
            if loose := sorted(n for n in audit.numbers(words) - here if len(n) > 1):
                out.append(
                    f"No source in this sentence has the number {', '.join(loose)}: {words[:120]}"
                )
            read = _even("\n".join([stated, *(known[i] for i in ids if i in known)]))
            for quote in _QUOTED.findall(words):
                if len(quote.split()) >= 4 and _even(quote).strip(" .,") not in read:
                    out.append(f"This quotation is not in the material: {quote[:120]}")
    return out


def linked(paragraph: str, look: Callable[[Cite, Sequence[UUID]], Sequence[Run]]) -> Paragraph:
    """The text with a real citation in the place of each ID."""
    runs: list[Run] = []
    seen: list[UUID] = []
    at = 0
    for found in MARK.finditer(paragraph):
        if before := paragraph[at : found.start()]:
            runs.append(Run(text=before))
        ids = [UUID(i) for i in _ids(found[2])]
        seen += ids
        cite = Cite(
            id=str(new_id()),
            sources=[CitedSource(reference_id=i) for i in ids],
            narrative=found[1] == "name",
        )
        runs += look(cite, seen)
        at = found.end()
    if rest := paragraph[at:]:
        runs.append(Run(text=rest))
    return Paragraph(runs=runs)
