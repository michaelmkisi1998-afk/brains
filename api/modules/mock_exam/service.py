"""Inspection: a practice score, marked the way examiners do. It is never a university mark.

Claude names each lost mark with its reason and place. The adding up is done here.
"""

from collections.abc import Sequence
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from ai import budget
from ai.gateway import Asked, For, Piece, Task
from core import jobs, switches
from core.activity import write_down
from core.database import new_id, transaction
from core.models import Job
from core.problems import Problem
from modules.audit import service as audit
from modules.audit.schemas import IssueShown
from modules.documents import service as documents
from modules.mock_exam.models import Loss, Part, Score
from modules.mock_exam.schemas import (
    Inspection,
    LossShown,
    LostMark,
    Marking,
    OlderScore,
    PartShown,
    ScoreShown,
)
from modules.research import service as research
from modules.rule_pack import service as rule_pack

MARK = Task("mock_exam", "1", Marking, most_tokens=20_000)
FIX_FIRST = 5
MISSING = "Missing from the document"
QUESTION = """Mark {what} as a fair university examiner does, with this mark sheet:

{sheet}

- For each part of the sheet, say whether this document has it. A part that is planned for later, \
such as the results of a study that has not been done, is not there. A part that should be there \
already and is missing is there, and loses its marks.
- Marks are lost only for a reason that you can point to. Give each reason its own line, with the \
marks it costs. What is good enough loses nothing.
- Together, the losses of a part cannot be more than its marks.
- The material lists weak points that were found before. If one of them explains the loss, give \
its issue_id. Give a new weak_point only if none does. Use one of the two, never both and never \
none.
- Never call this a university mark, and give no grade.

Ask what examiners ask: Does the title match the general objective? Are the specific objectives \
measurable, and do they come from the general one? Does the problem statement show the size of \
the problem and the gap? Does the literature review follow the objectives and end with a gap? Is \
there a reason for the sample size, and is the sampling described? Does each objective have its \
own analysis method? Can every result be checked against a table or figure? Do the conclusions \
come from the results, and the recommendations from the conclusions? Does every citation match \
the reference list?"""


def _name(document: UUID) -> str:
    return f"mock_exam:{document}"


def start(db: Session, project: UUID, user: UUID, document: UUID) -> None:
    """After Recon, so that each lost mark leads to a weak point that can be fixed."""
    switches.need(db, "ai")
    documents.show(db, project, document)
    if not audit.newest_finished(db, project, document):
        raise Problem(
            409,
            "recon_first",
            "Run Recon first",
            "The marks are explained by the weak points that Recon finds.",
            "Run Recon on this document, then come back.",
        )
    version, _ = documents.snapshot(db, project, user, document, "Before a practice score")
    if jobs.look(db, _name(document)):
        return  # It is being made already.
    budget.may_start(db, user)
    score = new_id()
    data = {"score": str(score), "document": str(document), "version": str(version.id)}
    name = _name(document)
    if jobs.start(db, "mock_exam", data, user=user, project=project, dedupe=name):
        write_down(db, "mock_exam.asked", actor=user, project=project, target=("score", score))


@jobs.handles("mock_exam", "slow")
def _run(job: Job) -> None:
    if not job.project_id or not job.user_id:
        raise jobs.CannotFinish("This job names no project.")
    project, user = job.project_id, job.user_id
    id, document, version = (UUID(job.input[k]) for k in ("score", "document", "version"))
    with transaction(project=project) as db:
        if db.scalar(select(Score.id).where(Score.project_id == project, Score.id == id)):
            return
        texts = audit.saved_texts(db, project, document, version)
        kind = documents.show(db, project, document).kind
        pack, sheet = rule_pack.mark_sheet(db, project)
        checked = audit.newest_finished(db, project, document)
        open_ones = [i for i in audit.issues(db, project, document, checked) if i.status == "open"]
        study = research.every(db, project)
    if not any(t.blocks for t in texts):
        raise jobs.CannotFinish("This document is empty. Write something first.")
    known = {str(i.id): i for i in open_ones}
    marking = _ask(
        For(project, user, job.id), kind, sheet, known, audit.pieces(texts, study), texts
    )
    there = {p.part for p in marking.parts if p.there}
    parts = [(m.part, Decimal(m.marks) if m.part in there else Decimal(0)) for m in sheet]
    if not any(marks for _, marks in parts):
        raise jobs.CannotFinish("BRAINS found no part of the mark sheet in this document yet.")
    here = {str(t.id): (f"{t.heading}\n{t.body}", len(t.blocks)) for t in texts}
    names = {t.id: t for t in texts}
    with transaction(project=project) as db:
        rows: dict[str, Part] = {}
        lost: dict[str, Decimal] = {}
        for one in marking.lost:
            lost[one.part] = lost.get(one.part, Decimal(0)) + Decimal(str(one.marks))
        available = sum((marks for _, marks in parts), Decimal(0))
        awarded = available - sum(lost.values(), Decimal(0))
        db.add(
            Score(
                id=id,
                project_id=project,
                document_version_id=version,
                rule_pack_id=pack,
                marks_available=available,
                marks_awarded=awarded,
                scaled_score=round(awarded / available * 100, 2),
                created_by=user,
            )
        )
        db.flush()
        for name, marks in parts:
            rows[name] = Part(
                id=new_id(),
                project_id=project,
                score_id=id,
                part_key=name,
                marks_available=marks,
                marks_awarded=marks - lost.get(name, Decimal(0)),
                created_by=user,
            )
            db.add(rows[name])
        db.flush()
        for one in marking.lost:
            issue = known.get(one.issue_id or "")
            section, page = (issue.section_id, issue.page) if issue else (None, None)
            number = issue.id if issue else None
            if one.weak_point:
                found = audit.finding(one.weak_point, here)
                [number] = audit.keep_issues(db, project, checked, texts, [found])
                section = found.section_id
                page = names[section].page_of(found.paragraph) if section else None
            place = names.get(section) if section else None
            db.add(
                Loss(
                    project_id=project,
                    part_id=rows[one.part].id,
                    marks_lost=Decimal(str(one.marks)),
                    reason=one.reason,
                    page=page,
                    location=(place.heading or "The first pages") if place else MISSING,
                    issue_id=number,
                    created_by=user,
                )
            )
        write_down(
            db, "mock_exam.done", actor=None, kind="system", project=project, target=("score", id)
        )


def _ask(
    who: For,
    kind: str,
    sheet: Sequence[rule_pack.Marks],
    known: dict[str, IssueShown],
    material: Sequence[Piece],
    texts: Sequence[audit.Text],
) -> Marking:
    here = {str(t.id): (f"{t.heading}\n{t.body}", len(t.blocks)) for t in texts}
    marks = {m.part: m.marks for m in sheet}
    parts = {p.id for p in material if p.kind == "component"}

    def bad(one: LostMark) -> list[str]:
        out: list[str] = []
        if one.part not in marks:
            return [f'"{one.part}" is not a part of the mark sheet']
        if one.marks <= 0 or one.marks * 2 != int(one.marks * 2):
            out.append(f"{one.marks} marks: use steps of 0.5, above 0")
        if (one.issue_id is None) == (one.weak_point is None):
            out.append("Each lost mark needs an issue_id or a weak_point, and not both")
        if one.issue_id is not None and one.issue_id not in known:
            out.append(f"There is no issue {one.issue_id}")
        if not one.reason.strip():
            out.append("A lost mark has no reason")
        if one.weak_point:
            out += audit.faults(one.weak_point, here, {str(p) for p in parts})
        return out

    def there(answer: Marking) -> set[str]:
        return {p.part for p in answer.parts if p.there}

    def over(answer: Marking) -> list[str]:
        out: list[str] = []
        for part, most in marks.items():
            gone = sum(x.marks for x in answer.lost if x.part == part)
            if gone > (most if part in there(answer) else 0):
                out.append(f'"{part}" loses more marks than it has')
        return out

    tries = 0

    def check(answer: Marking) -> list[str]:
        nonlocal tries
        tries += 1
        if sorted(p.part for p in answer.parts) != sorted(marks):
            return ["List every part of the mark sheet once, with its exact name"]
        return [] if tries > 1 else [f for x in answer.lost for f in bad(x)] + over(answer)

    issues = [
        Piece("issue", i.id, i.title, f"{i.explanation}\nIn: {i.section_name or 'missing'}")
        for i in known.values()
    ]
    lines = "\n".join(f"- {m.part}: {m.marks}" for m in sheet)
    question = QUESTION.format(what=audit.KINDS[kind], sheet=lines)
    answer = Asked(who, [*material, *issues]).ask(MARK, question, check)
    # After a second try, a loss without a good reason and place is not counted at all.
    left = {part: float(most) for part, most in marks.items() if part in there(answer)}
    good: list[LostMark] = []
    for one in answer.lost:
        if not bad(one) and one.marks <= left.get(one.part, 0):
            left[one.part] -= one.marks
            good.append(one)
    return Marking(parts=answer.parts, lost=good)


def show(db: Session, project: UUID, document: UUID) -> Inspection:
    documents.show(db, project, document)
    numbers = {v.id: v.number for v in documents.versions(db, project, document)}
    query = select(Score).where(Score.project_id == project)
    query = query.where(Score.document_version_id.in_(numbers)).order_by(Score.id.desc())
    scores = list(db.scalars(query.limit(20)))
    job = None if db.info.get("look_only") else jobs.newest(db, _name(document))
    failed = job if job and job.status in ("failed", "cancelled") else None
    return Inspection(
        being_marked=bool(job and job.status in ("queued", "running")),
        error=(failed.error_detail or "It was stopped.") if failed else None,
        score=_shown(db, project, document, scores[0], numbers) if scores else None,
        older=[
            OlderScore(
                created_at=s.created_at,
                version=numbers[s.document_version_id],
                score=float(s.scaled_score),
            )
            for s in scores[1:]
        ],
    )


def _shown(
    db: Session, project: UUID, document: UUID, score: Score, numbers: dict[UUID, int]
) -> ScoreShown:
    parts = list(
        db.scalars(
            select(Part)
            .where(Part.project_id == project, Part.score_id == score.id)
            .order_by(Part.id)
        )
    )
    by_part: dict[UUID, list[LossShown]] = {p.id: [] for p in parts}
    names = {p.id: p.part_key for p in parts}
    query = select(Loss).where(Loss.project_id == project, Loss.part_id.in_(by_part))
    rows = list(db.scalars(query.order_by(Loss.marks_lost.desc(), Loss.id)))
    settled = audit.resolved(db, project, [r.issue_id for r in rows if r.issue_id])
    for row in rows:
        by_part[row.part_id].append(
            LossShown(
                id=row.id,
                part=names[row.part_id],
                marks=float(row.marks_lost),
                reason=row.reason,
                place=row.location,
                page=row.page,
                issue_id=row.issue_id,
                settled=row.issue_id in settled,
            )
        )
    losses = [loss for some in by_part.values() for loss in some if not loss.settled]
    now = documents.current(db, project, document)
    return ScoreShown(
        id=score.id,
        created_at=score.created_at,
        version=numbers[score.document_version_id],
        score=float(score.scaled_score),
        awarded=float(score.marks_awarded),
        available=float(score.marks_available),
        parts=[
            PartShown(
                part=p.part_key,
                marks=float(p.marks_available),
                awarded=float(p.marks_awarded),
                losses=by_part[p.id],
            )
            for p in parts
            if p.marks_available
        ],
        not_counted=[p.part_key for p in parts if not p.marks_available],
        fix_first=sorted(losses, key=lambda x: -x.marks)[:FIX_FIRST],
        sheet_of=rule_pack.school_of(db, score.rule_pack_id),
        changed_since=not now or now.id != score.document_version_id,
    )
