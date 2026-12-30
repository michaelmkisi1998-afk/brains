"""The approval engine. Every change that BRAINS suggests goes this way, and none goes around it.

preparing:   a job works out the whole solution
ready:       the researcher sees before and after, and may edit it
applied:     approved and done everywhere, in one transaction. It can be undone.
rejected:    nothing was changed
out_of_date: what it was made for has changed since, so it must be prepared again

This module does not know what a section or an objective is. Their modules register here how to
read and change them, so that this one depends on none of them.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from core import jobs, stale
from core.activity import write_down
from core.database import new_id
from core.models import Job
from core.problems import Problem, not_found
from modules.solutions.models import Change, Proposal
from modules.solutions.schemas import (
    ChangeShown,
    Kind,
    Prepared,
    ProposalLine,
    ProposalShown,
    TargetKind,
)

MOST_SHOWN = 200


@dataclass(frozen=True)
class Now:
    """What a target holds at this moment."""

    name: str
    version: int
    content: dict[str, Any]
    document: UUID | None = None
    """Where it is, if it is part of a document."""


@dataclass(frozen=True)
class Wanted:
    target: UUID
    content: dict[str, Any]
    by_ai: bool
    """False once the researcher has edited it."""


Read = Callable[[Session, UUID, Sequence[UUID], bool], Mapping[UUID, Now]]
"""(db, project, ids, lock). A target that is gone is left out. With `lock`, nobody else can
change them until the transaction ends."""
Write = Callable[[Session, UUID, UUID, UUID, Sequence[Wanted]], None]
"""(db, project, user, proposal, changes)"""
Clean = Callable[[Session, UUID, dict[str, Any]], dict[str, Any]]
"""Checks what the researcher sends as their own wording. Raises a Problem if it cannot be."""


@dataclass(frozen=True)
class Handler:
    read: Read
    write: Write
    clean: Clean


_handlers: dict[TargetKind, Handler] = {}


def register(kind: TargetKind, read: Read, write: Write, clean: Clean) -> None:
    _handlers[kind] = Handler(read, write, clean)


Decided = Callable[[Session, UUID, UUID, UUID], None]
"""(db, project, user, issue), after a solution for a weak point was applied or undone."""
_after: list[Decided] = []


def after_each(action: Decided) -> None:
    _after.append(action)


# Preparing


def start(
    db: Session,
    project: UUID,
    user: UUID,
    kind: Kind,
    problem: str,
    *,
    job: UUID | None = None,
    issue: UUID | None = None,
    feedback: UUID | None = None,
    asked: str | None = None,
) -> Proposal:
    made = Proposal(
        id=new_id(),
        project_id=project,
        kind=kind,
        origin="ai",
        problem=problem,
        job_id=job,
        issue_id=issue,
        feedback_item_id=feedback,
        asked=asked,
        created_by=user,
    )
    db.add(made)
    db.flush()
    db.refresh(made)
    write_down(db, "solution.asked", actor=user, project=project, target=("solution", made.id))
    return made


def fill(db: Session, project: UUID, id: UUID, done: Prepared, *, origin: str = "ai") -> bool:
    """Saves the finished solution. Safe to repeat: False if it was filled before."""
    proposal = _find(db, project, id, lock=True)
    if proposal.status != "preparing":
        return False
    position, late = 0, False
    for kind, wanted in _by_kind(done.changes).items():
        now = _handlers[kind].read(db, project, [w.target_id for w in wanted], False)
        for change in wanted:
            here = now.get(change.target_id)
            if not here:
                raise jobs.CannotFinish("A part that this would change is not there any more.")
            if change.before == change.after:
                continue  # It would change nothing.
            late = late or here.content != change.before
            db.add(
                Change(
                    project_id=project,
                    proposal_id=id,
                    position=position,
                    operation=change.operation,
                    target_kind=kind,
                    target_id=change.target_id,
                    base_version=here.version,
                    before=change.before,
                    after=change.after,
                )
            )
            position += 1
    if not position:
        raise ValueError("A solution must change something")
    proposal.origin, proposal.status = origin, "out_of_date" if late else "ready"
    proposal.solution, proposal.rationale = done.solution, done.rationale
    proposal.remaining_weakness, proposal.alternatives = done.remaining_weakness, done.alternatives
    db.flush()
    return True


def fail(db: Session, project: UUID, id: UUID) -> None:
    proposal = _find(db, project, id, lock=True)
    if proposal.status == "preparing":
        proposal.status = "failed"


def _by_kind[C: Any](changes: Sequence[C]) -> dict[TargetKind, list[C]]:
    out: dict[TargetKind, list[C]] = {}
    for change in changes:
        out.setdefault(change.target_kind, []).append(change)
    # The research part first, then the text, then the reply that names the changed text.
    order: list[TargetKind] = ["component", "section", "feedback_item"]
    return {kind: out[kind] for kind in order if kind in out}


# Showing


def _find(db: Session, project: UUID, id: UUID, *, lock: bool = False) -> Proposal:
    query = select(Proposal).where(Proposal.project_id == project, Proposal.id == id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    if found := db.scalar(query):
        return found
    raise not_found()


def _changes(db: Session, project: UUID, id: UUID) -> list[Change]:
    query = select(Change).where(Change.project_id == project, Change.proposal_id == id)
    return list(db.scalars(query.order_by(Change.position)))


def _undone(db: Session, project: UUID, ids: Sequence[UUID]) -> set[UUID]:
    query = select(Proposal.undoes_proposal_id).where(Proposal.project_id == project)
    query = query.where(Proposal.undoes_proposal_id.in_(ids), Proposal.status == "applied")
    return {id for id in db.scalars(query) if id}


def every(
    db: Session, project: UUID, *, issue: UUID | None = None, feedback: UUID | None = None
) -> list[ProposalLine]:
    query = select(Proposal).where(Proposal.project_id == project)
    if issue:
        query = query.where(Proposal.issue_id == issue)
    if feedback:
        query = query.where(Proposal.feedback_item_id == feedback)
    rows = list(db.scalars(query.order_by(Proposal.id.desc()).limit(MOST_SHOWN)))
    undone = _undone(db, project, [r.id for r in rows])
    return [_line(row, undone) for row in rows]


def _line(row: Proposal, undone: set[UUID]) -> ProposalLine:
    line = ProposalLine.model_validate(row)
    line.can_undo = row.status == "applied" and row.kind != "undo" and row.id not in undone
    return line


def show(db: Session, project: UUID, id: UUID) -> ProposalShown:
    proposal = _find(db, project, id)
    error = None
    job = db.get(Job, proposal.job_id) if proposal.job_id and not _looking(db) else None
    if job and proposal.status in ("preparing", "failed"):
        jobs.look(db, job.dedupe_key or "")
        db.refresh(job)
        if job.status in ("failed", "cancelled"):
            error = job.error_detail or "It was stopped."
            if proposal.status == "preparing":
                proposal.status = "failed"
                db.flush()
                db.refresh(proposal)
    changes = _changes(db, project, id)
    names: dict[UUID, str] = {}
    # Before there is a change, only the job knows which document it is about.
    place = job.input.get("document") if job else None
    document = UUID(place) if place else None
    for kind, some in _by_kind(changes).items():
        now = _handlers[kind].read(db, project, [c.target_id for c in some], False)
        names |= {target: here.name for target, here in now.items()}
        document = next((here.document for here in now.values() if here.document), document)
    line = _line(proposal, _undone(db, project, [id]))
    shown = [
        ChangeShown(
            id=c.id,
            target_kind=cast("TargetKind", c.target_kind),
            target_id=c.target_id,
            name=names.get(c.target_id, ""),
            before=c.before,
            after=c.after,
            edited_after=c.edited_after,
        )
        for c in changes
    ]
    return ProposalShown(
        **line.model_dump(),
        rationale=proposal.rationale,
        remaining_weakness=proposal.remaining_weakness,
        alternatives=proposal.alternatives,
        reject_reason=proposal.reject_reason,
        error=error,
        document_id=document,
        changes=shown,
    )


def _looking(db: Session) -> bool:
    return bool(db.info.get("look_only"))


# Deciding


def is_preparing(db: Session, project: UUID, id: UUID) -> bool:
    """False once it was filled, failed or decided. Asking again would be for nothing."""
    return _find(db, project, id).status == "preparing"


def asked(db: Session, project: UUID, id: UUID) -> str:
    return _find(db, project, id).asked or ""


def _undecided(db: Session, project: UUID, id: UUID) -> Proposal:
    proposal = _find(db, project, id, lock=True)
    if proposal.status in ("applied", "rejected"):
        raise Problem(409, "already_decided", "This solution was already decided")
    if proposal.status == "out_of_date":
        raise _moved_on()
    if proposal.status != "ready":
        raise Problem(409, "not_ready", "This solution is not ready yet")
    return proposal


def _moved_on(*, keep: bool = False) -> Problem:
    return Problem(
        409,
        "out_of_date",
        "The text changed after this was prepared",
        "Nothing was changed, so that your newer text is safe.",
        "Prepare it again.",
        keep=keep,
    )


def edit(db: Session, project: UUID, id: UUID, change: UUID, after: dict[str, Any]) -> None:
    """The researcher's own wording is kept beside the first one."""
    _undecided(db, project, id)
    for one in _changes(db, project, id):
        if one.id == change:
            handler = _handlers[cast("TargetKind", one.target_kind)]
            one.edited_after = handler.clean(db, project, after)
            db.flush()
            return
    raise not_found()


def approve(db: Session, project: UUID, user: UUID, id: UUID) -> Proposal:
    """All of it or none of it. Refused if any target has changed since it was prepared."""
    proposal = _undecided(db, project, id)
    changes = _changes(db, project, id)
    if not _same(db, project, [(c, c.before) for c in changes]):
        proposal.status = "out_of_date"
        raise _moved_on(keep=True)
    wanted = [(c, c.edited_after or c.after, not c.edited_after) for c in changes]
    _write(db, project, user, proposal, wanted)
    return proposal


def _same(
    db: Session, project: UUID, wanted: Sequence[tuple[Change, dict[str, Any] | None]]
) -> bool:
    """Also holds every target still until the transaction ends."""
    expected = {c.id: content for c, content in wanted}
    for kind, some in _by_kind([c for c, _ in wanted]).items():
        now = _handlers[kind].read(db, project, [c.target_id for c in some], True)
        for change in some:
            here = now.get(change.target_id)
            if not here or here.content != expected[change.id]:
                return False
    return True


def _write(
    db: Session,
    project: UUID,
    user: UUID,
    proposal: Proposal,
    wanted: Sequence[tuple[Change, dict[str, Any], bool]],
) -> None:
    content = {c.id: (after, by_ai) for c, after, by_ai in wanted}
    changes = [c for c, _, _ in wanted]
    for kind, some in _by_kind(changes).items():
        todo = [Wanted(c.target_id, *content[c.id]) for c in some]
        _handlers[kind].write(db, project, user, proposal.id, todo)
    # What this solution changed was brought up to date by it.
    stale.clear(
        db,
        project,
        [
            (c.target_kind, c.target_id)  # pyright: ignore[reportArgumentType]
            for c in changes
            if c.target_kind in ("section", "component")
        ],
    )
    proposal.status, proposal.decided_by = "applied", user
    proposal.decided_at = datetime.now(UTC)
    db.flush()
    db.refresh(proposal)
    action = "solution.undone" if proposal.kind == "undo" else "solution.approved"
    target = ("solution", proposal.undoes_proposal_id or proposal.id)
    write_down(db, action, actor=user, project=project, target=target)
    if proposal.issue_id:
        for tell in _after:
            tell(db, project, user, proposal.issue_id)


def reject(db: Session, project: UUID, user: UUID, id: UUID, reason: str) -> Proposal:
    proposal = _find(db, project, id, lock=True)
    if proposal.status not in ("ready", "out_of_date"):
        _undecided(db, project, id)
    proposal.status, proposal.decided_by = "rejected", user
    proposal.decided_at, proposal.reject_reason = datetime.now(UTC), reason[:1000] or None
    db.flush()
    db.refresh(proposal)
    write_down(db, "solution.rejected", actor=user, project=project, target=("solution", id))
    return proposal


def undo(db: Session, project: UUID, user: UUID, id: UUID, *, anyway: bool = False) -> Proposal:
    """Puts the old content back as something new. The history keeps both."""
    old = _find(db, project, id, lock=True)
    if old.status != "applied" or old.kind == "undo":
        raise Problem(409, "nothing_to_undo", "There is nothing to undo here")
    if _undone(db, project, [id]):
        raise Problem(409, "already_undone", "This was already undone")
    changes = [c for c in _changes(db, project, id) if c.before is not None]
    today = _today(db, project, changes)
    if not _same(db, project, [(c, c.edited_after or c.after) for c in changes]):
        if not anyway:
            raise Problem(
                409,
                "changed_since",
                "This was changed again after you approved it",
                "Going back would also take away what you wrote since.",
                "Go back anyway, or keep it as it is. The history keeps today's text.",
            )
        if len(today) < len(changes):
            raise Problem(409, "target_gone", "What this changed is not there any more")
    back = Proposal(
        id=new_id(),
        project_id=project,
        kind="undo",
        origin="researcher",
        status="ready",
        problem=old.problem,
        solution="Back to how it was",
        undoes_proposal_id=id,
        issue_id=old.issue_id,
        feedback_item_id=old.feedback_item_id,
        created_by=user,
    )
    db.add(back)
    db.flush()
    made: list[tuple[Change, dict[str, Any], bool]] = []
    for c in changes:
        before = cast("dict[str, Any]", c.before)
        reverse = Change(
            id=new_id(),
            project_id=project,
            proposal_id=back.id,
            position=c.position,
            operation=c.operation,
            target_kind=c.target_kind,
            target_id=c.target_id,
            base_version=c.base_version,
            before=today[c.id],  # So that what was written since is kept in the history.
            after=before,
        )
        db.add(reverse)
        made.append((reverse, before, False))
    db.flush()
    _write(db, project, user, back, made)
    return back


def _today(db: Session, project: UUID, changes: Sequence[Change]) -> dict[UUID, dict[str, Any]]:
    """What stands there now, by change, held still. One whose target is gone is left out."""
    out: dict[UUID, dict[str, Any]] = {}
    for kind, some in _by_kind(changes).items():
        now = _handlers[kind].read(db, project, [c.target_id for c in some], True)
        out |= {c.id: now[c.target_id].content for c in some if c.target_id in now}
    return out


def turned_down(
    db: Session, project: UUID, *, issue: UUID | None = None, feedback: UUID | None = None
) -> list[tuple[str, str]]:
    """Earlier solutions that the researcher did not want, and why. For the next one."""
    lines = every(db, project, issue=issue, feedback=feedback)
    ids = [line.id for line in lines if line.status == "rejected"]
    query = select(Proposal).where(Proposal.project_id == project, Proposal.id.in_(ids))
    return [(p.solution or "", p.reject_reason or "") for p in db.scalars(query)]
