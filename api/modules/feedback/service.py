"""Orders: the supervisor's comments, as the researcher types them in. Open or Resolved.

There is no account for a supervisor. The researcher answers each comment, and the response table
shows what was changed for it.
"""

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ai import budget
from ai.gateway import For, Piece, Task
from core import jobs, switches
from core.activity import write_down
from core.database import new_id, transaction
from core.models import Job
from core.problems import Problem, changed_elsewhere, not_found
from core.repeats import once
from modules.audit import service as audit
from modules.documents import service as documents
from modules.feedback import rules
from modules.feedback.models import FeedbackItem
from modules.feedback.schemas import (
    Changed,
    CommentShown,
    CommentText,
    CommentWithChanges,
    NewComments,
    Orders,
    SolutionWithReply,
)
from modules.solutions import service as solutions
from modules.solutions.schemas import NewChange, ProposalShown
from modules.solutions.service import Now, Wanted

MOST = 1000
ANSWER = Task("answer_comment", "3", SolutionWithReply, most_tokens=16_000)
ABOUT = """It is the comment {id} in the material: the words of the researcher's supervisor.
It is about: {place}
Work out what the supervisor wants to be better in the document, and answer all of that."""


# Showing


def _rows(db: Session, project: UUID) -> list[FeedbackItem]:
    query = select(FeedbackItem).where(FeedbackItem.project_id == project)
    return list(db.scalars(query.order_by(FeedbackItem.number)))


def _find(db: Session, project: UUID, id: UUID, *, lock: bool = False) -> FeedbackItem:
    query = select(FeedbackItem).where(FeedbackItem.project_id == project, FeedbackItem.id == id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    if found := db.scalar(query):
        return found
    raise not_found()


def every(db: Session, project: UUID, only: UUID | None = None) -> list[CommentShown]:
    rows = _rows(db, project)
    numbers = {r.id: r.number for r in rows}
    rows = [r for r in rows if only in (None, r.id)]
    places = {r.section_id for r in rows if r.section_id}
    here = documents.find_sections(db, project, places)
    out: list[CommentShown] = []
    for row in rows:
        section = here.get(row.section_id) if row.section_id else None
        like = numbers.get(row.similar_to_id) if row.similar_to_id else None
        shown = {
            name: getattr(row, name) for name in CommentShown.model_fields if hasattr(row, name)
        }
        shown |= {
            "section_name": (section.heading or "The first pages") if section else None,
            "like_number": like,
        }
        out.append(CommentShown.model_validate(shown))
    return out


def orders(db: Session, project: UUID) -> Orders:
    return Orders(items=sorted(every(db, project), key=lambda c: (c.status != "open", c.number)))


def one(db: Session, project: UUID, id: UUID) -> CommentShown:
    _find(db, project, id)
    return every(db, project, id)[0]


def with_changes(
    db: Session,
    project: UUID,
    comments: Sequence[CommentShown],
    now: Mapping[UUID, tuple[str, list[str]]] | None = None,
) -> list[CommentWithChanges]:
    """Also what was changed for each one. This compares whole sections, so many comments at once
    are for the worker. `now` has the sections as they are in one saved version."""
    rows = {r.id: r for r in _rows(db, project)}
    out: list[CommentWithChanges] = []
    for comment in comments:
        row = rows.get(comment.id)
        changes = _changes(db, project, row, now or {}) if row else []
        out.append(CommentWithChanges(**comment.model_dump(), changes=changes))
    return out


def _applied(db: Session, project: UUID, id: UUID) -> list[ProposalShown]:
    """The solutions that stand for a comment, oldest first. An undone one does not count."""
    lines = reversed(solutions.every(db, project, feedback=id))
    return [solutions.show(db, project, line.id) for line in lines if line.can_undo]


def _lines(content: Any) -> list[str]:
    return [documents.words([block]) for block in documents.blocks_of(content)]


def _changes(
    db: Session, project: UUID, row: FeedbackItem, saved: Mapping[UUID, tuple[str, list[str]]]
) -> list[Changed]:
    first: dict[UUID, tuple[str, list[str]]] = {}
    last: dict[UUID, tuple[str, list[str]]] = {}
    for proposal in _applied(db, project, row.id):
        for change in proposal.changes:
            if change.target_kind == "section" and change.before:
                old, new = change.before, change.edited_after or change.after
                first.setdefault(change.target_id, (old["heading"], _lines(old["blocks"])))
                last[change.target_id] = (new["heading"], _lines(new["blocks"]))
    here = documents.find_sections(
        db, project, {*first, *([row.section_id] if row.section_id else [])}
    )
    if row.section_id and row.before_version_id:
        # The researcher's own changes count too, not only those of a solution.
        old = documents.section_version(db, project, row.before_version_id)
        first[row.section_id] = (old.heading, _lines(old.content))
        if row.after_version_id:
            new = documents.section_version(db, project, row.after_version_id)
            last[row.section_id] = (new.heading, _lines(new.content))
        elif row.section_id in saved:
            last[row.section_id] = saved[row.section_id]
        elif now := here.get(row.section_id):
            last[row.section_id] = (now.heading, _lines(now.draft_content))
    out: list[Changed] = []
    for section, (name, before) in first.items():
        heading, after = last.get(section, (name, []))
        old, new = rules.difference([name, *before], [heading, *after])
        if old or new:
            place = here.get(section)
            out.append(
                Changed(
                    section_id=section,
                    document_id=place.document_id if place else None,
                    section_name=(place.heading if place else heading) or "The first pages",
                    before=old,
                    after=new,
                )
            )
    return out


# Changing


def _hold(db: Session, project: UUID, sections: set[UUID | None]) -> None:
    """The document before the comment, in the same order as an approval takes them. The other way
    round, the two could wait for each other for ever."""
    documents.hold(db, project, [id for id in sections if id])


def _saved(db: Session, project: UUID, user: UUID, section: UUID, label: str) -> UUID:
    """The saved version of this section as it is now."""
    found = documents.find_sections(db, project, [section]).get(section)
    if not found:
        raise not_found()
    version, _ = documents.snapshot(db, project, user, found.document_id, label)
    inside = documents.version(db, project, found.document_id, version.id)[1]
    return next(v.id for v in inside if v.section_id == section)


def add(
    db: Session, project: UUID, user: UUID, body: NewComments, key: str | None = None
) -> Orders:
    first = new_id()
    if once(db, user, f"feedback.add:{project}", key, body, first):
        return orders(db, project)
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(f"orders:{project}", 0))))
    rows = _rows(db, project)
    if len(rows) + len(body.items) > MOST:
        raise Problem(409, "too_many_comments", "This project has too many comments")
    settled = {r.number: rules.words_of(r.comment) for r in rows if r.status == "resolved"}
    ids = {r.number: r.id for r in rows}
    number = max(ids, default=0)
    label = "Before a supervisor's comment"
    places = dict.fromkeys(item.section_id for item in body.items if item.section_id)
    before = {place: _saved(db, project, user, place, label) for place in places}
    for item in body.items:
        number += 1
        like = rules.alike(item.comment, settled)
        row = FeedbackItem(
            id=new_id(),
            project_id=project,
            number=number,
            comment=item.comment,
            section_id=item.section_id,
            received_on=item.received_on,
            before_version_id=before[item.section_id] if item.section_id else None,
            similar_to_id=ids[like] if like else None,
            created_by=user,
        )
        db.add(row)
        db.flush()
        write_down(db, "comment.added", actor=user, project=project, target=("feedback", row.id))
    return orders(db, project)


def change(
    db: Session, project: UUID, user: UUID, id: UUID, body: CommentText, version: int
) -> CommentShown:
    _hold(db, project, {_find(db, project, id).section_id, body.section_id})
    row = _find(db, project, id, lock=True)
    if row.row_version != version:
        raise changed_elsewhere()
    if row.status == "resolved" and not body.reply:
        raise _needs_reply()
    if body.section_id != row.section_id:
        label = "Before a supervisor's comment"
        row.section_id = body.section_id
        row.before_version_id = (
            _saved(db, project, user, body.section_id, label) if body.section_id else None
        )
        row.after_version_id = None
    row.comment, row.received_on, row.reply = body.comment, body.received_on, body.reply or None
    db.flush()
    db.refresh(row)
    return one(db, project, id)


def _needs_reply() -> Problem:
    return Problem(
        409,
        "needs_reply",
        "Write a reply first",
        "The response table shows your supervisor what you did about each comment.",
        "Say what you changed, or why you did not.",
    )


def settle(db: Session, project: UUID, user: UUID, id: UUID, *, resolved: bool) -> CommentShown:
    _hold(db, project, {_find(db, project, id).section_id})
    row = _find(db, project, id, lock=True)
    if (row.status == "resolved") != resolved:
        if resolved and not row.reply:
            raise _needs_reply()
        if resolved and row.section_id and documents.find_sections(db, project, [row.section_id]):
            label = "A supervisor's comment was resolved"
            row.after_version_id = _saved(db, project, user, row.section_id, label)
        elif not resolved:
            row.after_version_id = None
        row.status = "resolved" if resolved else "open"
        row.resolved_at = datetime.now(UTC) if resolved else None
        db.flush()
        db.refresh(row)
        action = "comment.resolved" if resolved else "comment.reopened"
        write_down(db, action, actor=user, project=project, target=("feedback", id))
    return one(db, project, id)


# Solutions


def solve(db: Session, project: UUID, user: UUID, id: UUID, document: UUID) -> UUID:
    """Prepares the change and the reply. The same one if it waits for a decision."""
    switches.need(db, "ai")
    row = _find(db, project, id, lock=True)
    documents.show(db, project, document)
    if row.status == "resolved":
        raise Problem(409, "already_resolved", "This comment is resolved")
    for line in solutions.every(db, project, feedback=id):
        if line.status in ("preparing", "ready"):
            return line.id
    budget.may_start(db, user)
    problem = f"Comment {row.number}: {row.comment}"[:1000]
    made = solutions.start(db, project, user, "feedback_reply", problem, feedback=id)
    data = {"solution": str(made.id), "comment": str(id), "document": str(document)}
    name = f"solution:{made.id}"
    made.job_id = jobs.start(db, "comment_solution", data, user=user, project=project, dedupe=name)
    db.flush()
    return made.id


@jobs.handles("comment_solution", "slow")
def _solve(job: Job) -> None:
    if not job.project_id or not job.user_id:
        raise jobs.CannotFinish("This job names no project.")
    project, id = job.project_id, UUID(job.input["comment"])
    document = UUID(job.input["document"])
    with transaction(project=project) as db:
        if not solutions.is_preparing(db, project, UUID(job.input["solution"])):
            return
        row = _find(db, project, id)
        sections = {row.section_id} if row.section_id else set[UUID]()
        found = documents.find_sections(db, project, sections)
        place = next((f"section {s}" for s in found), "no named section")
        about = ABOUT.format(id=id, place=place)
        stated = Piece("comment", id, "Supervisor's comment", row.comment)
        before = {"reply": row.reply or ""}
        refused = solutions.turned_down(db, project, feedback=id)
    who = For(project, job.user_id, job.id)
    prepared, answer = audit.work_out(
        who, document, about, stated, sections, set(), refused, ANSWER, may_change_nothing=True
    )
    after = {"reply": answer.reply}
    reply = NewChange(target_kind="feedback_item", target_id=id, before=before, after=after)
    prepared.changes.append(reply)
    with transaction(project=project) as db:
        solutions.fill(db, project, UUID(job.input["solution"]), prepared)


# As a target of a solution


def _read(db: Session, project: UUID, ids: Sequence[UUID], lock: bool) -> dict[UUID, Now]:
    query = select(FeedbackItem).where(FeedbackItem.project_id == project)
    query = query.where(FeedbackItem.id.in_(ids)).order_by(FeedbackItem.id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    return {
        r.id: Now(f"Reply to comment {r.number}", r.row_version, {"reply": r.reply or ""})
        for r in db.scalars(query)
    }


def _write(
    db: Session, project: UUID, user: UUID, proposal: UUID, changes: Sequence[Wanted]
) -> None:
    for change in changes:
        row = _find(db, project, change.target, lock=True)
        reply = change.content["reply"] or None
        if not reply and row.status == "resolved":  # Its reply is taken back by an undo.
            row.status, row.resolved_at, row.after_version_id = "open", None, None
        row.reply = reply
    db.flush()


def _clean(db: Session, project: UUID, after: dict[str, Any]) -> dict[str, Any]:
    reply = after.get("reply")
    if set(after) != {"reply"} or not isinstance(reply, str) or not 0 < len(reply.strip()) <= 5000:
        raise Problem(422, "not_valid", "This reply cannot be saved")
    return {"reply": reply.strip()}


solutions.register("feedback_item", _read, _write, _clean)
