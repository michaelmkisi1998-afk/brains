"""The analysis plan: which method answers each objective, agreed before the data are seen.

A locked plan never changes. A change is a new version, with the reason and whether the data had
already been seen. An analysis that was added after that is exploratory, and says so.
"""

import json
from collections.abc import Sequence
from hashlib import sha256
from typing import Any
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from core.activity import write_down
from core.database import new_id
from core.problems import Problem, changed_elsewhere, not_found
from core.repeats import once
from modules.analysis.methods import MEASURED, METHODS, QUALITATIVE, Used, advise, wrong
from modules.analysis.models import Plan, PlanChange, PlanStep, StepVariable
from modules.analysis.schemas import (
    Lock,
    MethodShown,
    PlanChangeShown,
    PlanLine,
    Plans,
    PlanShown,
    PlanText,
    Question,
    RoleNeeded,
    StepShown,
    StepText,
    StepVariableIn,
    StepVariableShown,
    Suggested,
)
from modules.analysis.sizes import newest_size as newest_size
from modules.research import service as research
from modules.research.schemas import ComponentShown

MOST_STEPS = 60
Parts = dict[UUID, ComponentShown]


def methods() -> list[MethodShown]:
    return [
        MethodShown(
            key=key,
            name=how.name,
            does=how.does,
            assumes=list(how.assumes),
            backup=how.backup,
            roles=[RoleNeeded(role=n.role, least=n.least, most=n.most) for n in how.needs],
            asks_groups=how.groups is not None,
        )
        for key, how in METHODS.items()
    ]


# Reading


def _parts(db: Session, project: UUID) -> Parts:
    return {part.id: part for part in research.every(db, project)}


def _plans(db: Session, project: UUID) -> list[Plan]:
    query = select(Plan).where(Plan.project_id == project).order_by(Plan.number)
    return list(db.scalars(query))


def _hold(db: Session, project: UUID) -> None:
    """One change to a project's plans at a time, so that only one is locked and one is a draft."""
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(f"plans:{project}", 0))))


def _find(db: Session, project: UUID, id: UUID) -> Plan:
    if found := db.scalar(select(Plan).where(Plan.project_id == project, Plan.id == id)):
        return found
    raise not_found()


def _draft(db: Session, project: UUID, id: UUID) -> Plan:
    _hold(db, project)
    query = select(Plan).where(Plan.project_id == project, Plan.id == id).with_for_update()
    row = db.scalar(query.execution_options(populate_existing=True))
    if not row:
        raise not_found()
    if row.status == "locked":
        raise Problem(
            409,
            "plan_locked",
            "This plan is locked",
            "A locked plan cannot change, so that nobody can fit it to the results.",
            "Make a new version, and give the reason when you lock it.",
        )
    return row


def _steps(db: Session, plan: UUID) -> list[PlanStep]:
    query = select(PlanStep).where(PlanStep.plan_id == plan)
    return list(db.scalars(query.order_by(PlanStep.position)))


def _variables(db: Session, plan: UUID) -> dict[UUID, list[StepVariable]]:
    out: dict[UUID, list[StepVariable]] = {}
    query = select(StepVariable).where(StepVariable.plan_id == plan).order_by(StepVariable.id)
    for row in db.scalars(query):
        out.setdefault(row.step_id, []).append(row)
    return out


def _name(part: ComponentShown | None) -> str:
    return str(part.details.get("name") or part.content) if part else "A variable that was removed"


def _used(parts: Parts, wanted: Sequence[StepVariable | StepVariableIn]) -> list[Used]:
    out: list[Used] = []
    for one in wanted:
        part = parts.get(one.variable_id)
        measured = part.details.get("measurement") if part else None
        level = MEASURED[measured] if measured else None
        out.append(Used(_name(part), one.role, level))  # pyright: ignore[reportArgumentType]
    return out


def _wrong_with(step: PlanStep, parts: Parts, variables: Sequence[StepVariable]) -> list[str]:
    out: list[str] = []
    objective = parts.get(step.objective_id)
    if not objective or objective.status != "confirmed":
        out.append("Its objective is not a confirmed part of the study any more.")
    if any(v.variable_id not in parts for v in variables):
        out.append("It uses a variable that was removed from the study.")
    here = [v for v in variables if v.variable_id in parts]
    return out + wrong(step.method, _used(parts, here), step.params.get("groups"))


def _line(row: Plan) -> PlanLine:
    return PlanLine(
        id=row.id,
        number=row.number,
        status=row.status,  # pyright: ignore[reportArgumentType]
        locked_at=row.locked_at,
        replaced=row.superseded_at is not None,
        made_after_data=row.made_after_data,
    )


def _name_of(method: str | None) -> str | None:
    return METHODS[method].name if method else None


def _step(
    step: PlanStep, parts: Parts, variables: Sequence[StepVariable], *, check: bool
) -> StepShown:
    return StepShown(
        id=step.id,
        row_version=step.row_version,
        position=step.position,
        objective_id=step.objective_id,
        question_id=step.question_id,
        hypothesis_id=step.hypothesis_id,
        method=step.method,
        method_name=METHODS[step.method].name,
        backup_method=step.backup_method,
        backup_name=_name_of(step.backup_method),
        groups=step.params.get("groups"),
        assumptions=step.assumptions,
        rationale=step.rationale,
        is_exploratory=step.is_exploratory,
        variables=[
            StepVariableShown(
                variable_id=v.variable_id,
                name=_name(parts.get(v.variable_id)),
                role=v.role,  # pyright: ignore[reportArgumentType]
            )
            for v in variables
        ],
        problems=_wrong_with(step, parts, variables) if check else [],
    )


def _missing(row: Plan, steps: Sequence[PlanStep], parts: Parts) -> list[str]:
    out: list[str] = []
    wanted = [
        p
        for p in parts.values()
        if p.kind == "objective" and p.status == "confirmed" and p.details["scope"] == "specific"
    ]
    if not wanted:
        out.append("Confirm at least one specific objective first.")
    planned = {s.objective_id for s in steps}
    for part in wanted:
        if part.id not in planned:
            out.append(f'No analysis answers this objective: "{part.content[:200]}".')
    if any(s.method not in QUALITATIVE for s in steps):
        if not row.primary_outcome_id:
            out.append("Choose the main outcome.")
        elif row.primary_outcome_id not in parts:
            out.append("The main outcome was removed from the study. Choose another one.")
        if not row.missing_data_approach:
            out.append("Say what you will do about missing answers.")
    return out


def _out_of_date(
    db: Session,
    project: UUID,
    row: Plan,
    steps: Sequence[PlanStep],
    variables: dict[UUID, list[StepVariable]],
    parts: Parts,
) -> list[UUID]:
    if not row.locked_at or row.superseded_at:
        return []
    ids = {s.objective_id for s in steps} | {v.variable_id for vs in variables.values() for v in vs}
    if row.primary_outcome_id:
        ids.add(row.primary_outcome_id)
    changed = research.changed_since(db, project, ids, row.locked_at)
    return sorted(changed | {i for i in ids if i not in parts})


def show(db: Session, project: UUID, id: UUID) -> PlanShown:
    row = _find(db, project, id)
    parts, steps, variables = _parts(db, project), _steps(db, id), _variables(db, id)
    draft = row.status == "draft"
    return PlanShown(
        **_line(row).model_dump(),
        row_version=row.row_version,
        significance_level=float(row.significance_level),
        primary_outcome_id=row.primary_outcome_id,
        subgroups=row.subgroups,
        missing_data_approach=row.missing_data_approach,
        checksum=row.plan_sha256.hex() if row.plan_sha256 else None,
        steps=[_step(s, parts, variables.get(s.id, []), check=draft) for s in steps],
        problems=_missing(row, steps, parts) if draft else [],
        out_of_date=_out_of_date(db, project, row, steps, variables, parts),
    )


def locked(db: Session, project: UUID) -> PlanShown | None:
    """The one locked plan that stands."""
    query = select(Plan.id).where(Plan.project_id == project, Plan.status == "locked")
    id = db.scalar(query.where(Plan.superseded_at.is_(None)))
    return show(db, project, id) if id else None


def every(db: Session, project: UUID) -> Plans:
    rows = _plans(db, project)
    numbers = {r.id: r.number for r in rows}
    query = select(PlanChange).where(PlanChange.project_id == project).order_by(PlanChange.id)
    changes = list(db.scalars(query))
    return Plans(
        plans=[_line(r) for r in reversed(rows)],
        changes=[
            PlanChangeShown(
                from_number=numbers[c.from_plan_id],
                to_number=numbers[c.to_plan_id],
                reason=c.reason,
                data_already_seen=c.data_already_seen,
                changes=c.changes,
                made_at=c.created_at,
            )
            for c in reversed(changes)
        ],
        data_seen=_seen(rows, changes),
    )


def _seen(rows: Sequence[Plan], changes: Sequence[PlanChange]) -> bool:
    return any(r.made_after_data for r in rows) or any(c.data_already_seen for c in changes)


def suggest(db: Session, project: UUID, body: Question) -> Suggested:
    parts = _parts(db, project)
    _own(parts, [v.variable_id for v in body.variables], "variable")
    used = _used(parts, body.variables)
    if found := advise(used, body.groups):
        how = METHODS[found.method]
        return Suggested(
            method=found.method,
            method_name=how.name,
            why=found.why,
            backup_method=how.backup,
            assumptions=list(how.assumes),
        )
    unknown = [u.name for u in used if u.level is None]
    if unknown:
        why = f'Say how "{unknown[0]}" is measured first.'
    elif not any(u.role in ("outcome", "event") for u in used):
        why = "Choose the outcome first: what do you want to know about?"
    else:
        why = "Say how many groups you compare."
    return Suggested(method=None, method_name=None, why=why, backup_method=None, assumptions=[])


# Changing a draft


def _own(parts: Parts, ids: Sequence[UUID], kind: str) -> None:
    if any(id not in parts or parts[id].kind != kind for id in ids):
        raise not_found()


def make(db: Session, project: UUID, user: UUID, key: str | None = None) -> PlanShown:
    """The first plan is empty. A later one starts as a copy of the locked one."""
    id = new_id()
    if first := once(db, user, f"plan.make:{project}", key, Question(variables=[]), id):
        return show(db, project, first)
    _hold(db, project)
    rows = _plans(db, project)
    if any(r.status == "draft" for r in rows):
        raise Problem(409, "draft_waiting", "There is already a draft", "", "Finish that one.")
    old = next((r for r in rows if r.status == "locked" and not r.superseded_at), None)
    row = Plan(
        id=id,
        project_id=project,
        created_by=user,
        number=max((r.number for r in rows), default=0) + 1,
    )
    if old:
        row.previous_plan_id = old.id
        for name in (
            *("significance_level", "primary_outcome_id", "subgroups"),
            *("missing_data_approach", "made_after_data"),
        ):
            setattr(row, name, getattr(old, name))
    db.add(row)
    db.flush()
    if old:
        _copy(db, project, user, old.id, id)
    write_down(db, "plan.made", actor=user, project=project, target=("plan", id))
    db.flush()
    db.refresh(row)
    return show(db, project, id)


def _copy(db: Session, project: UUID, user: UUID, old: UUID, new: UUID) -> None:
    variables = _variables(db, old)
    same = ("position", "objective_id", "question_id", "hypothesis_id", "method", "backup_method")
    for step in _steps(db, old):
        copied = PlanStep(id=new_id(), project_id=project, plan_id=new, created_by=user)
        for name in (*same, "assumptions", "params", "rationale", "is_exploratory"):
            setattr(copied, name, getattr(step, name))
        db.add(copied)
        db.flush()
        for one in variables.get(step.id, []):
            _add_variable(db, project, user, copied, one.variable_id, one.role)
    db.flush()


def _add_variable(
    db: Session, project: UUID, user: UUID, step: PlanStep, variable: UUID, role: str
) -> None:
    db.add(
        StepVariable(
            id=new_id(),
            project_id=project,
            created_by=user,
            plan_id=step.plan_id,
            step_id=step.id,
            variable_id=variable,
            role=role,
        )
    )


def write(db: Session, project: UUID, id: UUID, body: PlanText, version: int) -> PlanShown:
    row = _draft(db, project, id)
    if row.row_version != version:
        raise changed_elsewhere()
    if body.primary_outcome_id:
        _own(_parts(db, project), [body.primary_outcome_id], "variable")
    for name, value in body.model_dump().items():
        setattr(row, name, value)
    db.flush()
    db.refresh(row)
    return show(db, project, id)


def _checked(db: Session, project: UUID, body: StepText) -> dict[str, Any]:
    if body.method not in METHODS or (body.backup_method and body.backup_method not in METHODS):
        raise Problem(422, "unknown_method", "BRAINS does not know this method")
    if body.backup_method == body.method:
        raise Problem(422, "same_backup", "The backup is the same method", "", "Choose another.")
    pairs = [(v.variable_id, v.role) for v in body.variables]
    if len(set(pairs)) < len(pairs):
        raise Problem(422, "twice", "A variable is there twice in the same place")
    parts = _parts(db, project)
    _own(parts, [body.objective_id], "objective")
    _own(parts, [i for i in [body.question_id] if i], "question")
    _own(parts, [i for i in [body.hypothesis_id] if i], "hypothesis")
    _own(parts, [i for i, _ in pairs], "variable")
    return {
        "objective_id": body.objective_id,
        "question_id": body.question_id,
        "hypothesis_id": body.hypothesis_id,
        "method": body.method,
        "backup_method": body.backup_method,
        "assumptions": list(METHODS[body.method].assumes),
        "params": {"groups": body.groups} if body.groups else {},
        "rationale": body.rationale,
    }


def _put_variables(db: Session, project: UUID, user: UUID, step: PlanStep, body: StepText) -> None:
    db.execute(delete(StepVariable).where(StepVariable.step_id == step.id))
    for one in body.variables:
        _add_variable(db, project, user, step, one.variable_id, one.role)
    db.flush()


def add_step(
    db: Session, project: UUID, user: UUID, plan: UUID, body: StepText, key: str | None = None
) -> PlanShown:
    id = new_id()
    if once(db, user, f"plan.step:{plan}", key, body, id):
        return show(db, project, plan)
    _draft(db, project, plan)
    steps = _steps(db, plan)
    if len(steps) >= MOST_STEPS:
        raise Problem(409, "too_many_steps", "This plan has too many analyses")
    row = PlanStep(id=id, project_id=project, plan_id=plan, created_by=user)
    row.position = max((s.position for s in steps), default=0) + 1
    for name, value in _checked(db, project, body).items():
        setattr(row, name, value)
    db.add(row)
    db.flush()
    _put_variables(db, project, user, row, body)
    return show(db, project, plan)


def _find_step(db: Session, project: UUID, plan: UUID, id: UUID) -> PlanStep:
    query = select(PlanStep).where(PlanStep.project_id == project, PlanStep.plan_id == plan)
    if found := db.scalar(query.where(PlanStep.id == id)):
        return found
    raise not_found()


def change_step(
    db: Session, project: UUID, user: UUID, plan: UUID, id: UUID, body: StepText, version: int
) -> PlanShown:
    _draft(db, project, plan)
    row = _find_step(db, project, plan, id)
    if row.row_version != version:
        raise changed_elsewhere()
    for name, value in _checked(db, project, body).items():
        setattr(row, name, value)
    row.updated_at = func.now()  # So that a change of the variables alone counts as one too.
    db.flush()
    _put_variables(db, project, user, row, body)
    db.refresh(row)
    return show(db, project, plan)


def remove_step(db: Session, project: UUID, plan: UUID, id: UUID) -> PlanShown:
    _draft(db, project, plan)
    db.delete(_find_step(db, project, plan, id))
    db.flush()
    return show(db, project, plan)


# Locking


def _analysis(step: PlanStep, variables: Sequence[StepVariable]) -> str:
    """What makes two analyses the same one: not the words that explain it."""
    used = sorted((v.role, str(v.variable_id)) for v in variables)
    what = [str(step.objective_id), step.method, step.backup_method, step.params, used]
    return json.dumps(what, sort_keys=True)


def checksum(row: Plan, steps: Sequence[PlanStep], used: dict[UUID, list[StepVariable]]) -> bytes:
    """Of everything that a locked plan says. Anybody can work it out again from the saved rows."""
    plan = {
        "number": row.number,
        "significance_level": f"{row.significance_level:.3f}",
        "primary_outcome": str(row.primary_outcome_id or ""),
        "subgroups": row.subgroups,
        "missing_data": row.missing_data_approach or "",
        "made_after_data": row.made_after_data,
        "steps": [
            {
                "analysis": _analysis(s, used.get(s.id, [])),
                "question": str(s.question_id or ""),
                "hypothesis": str(s.hypothesis_id or ""),
                "assumptions": s.assumptions,
                "rationale": s.rationale,
                "exploratory": s.is_exploratory,
            }
            for s in steps
        ],
    }
    return sha256(json.dumps(plan, sort_keys=True, ensure_ascii=False).encode()).digest()


def lock(db: Session, project: UUID, user: UUID, id: UUID, body: Lock, version: int) -> PlanShown:
    row = _draft(db, project, id)
    if row.row_version != version:
        raise changed_elsewhere()
    parts, steps, used = _parts(db, project), _steps(db, id), _variables(db, id)
    stops = _missing(row, steps, parts)
    stops += [w for s in steps for w in _wrong_with(s, parts, used.get(s.id, []))]
    if stops:
        raise Problem(409, "plan_not_ready", "The plan is not ready", stops[0], "Put this right.")
    rows = _plans(db, project)
    logged = list(db.scalars(select(PlanChange).where(PlanChange.project_id == project)))
    seen = body.data_already_seen or _seen(rows, logged)
    old = next((r for r in rows if r.status == "locked" and not r.superseded_at), None)
    if old:
        _replace(db, project, user, old, row, body.reason, seen, steps, used, parts)
    else:
        row.made_after_data = seen
    row.status, row.locked_by, row.locked_at = "locked", user, func.now()
    row.plan_sha256 = checksum(row, steps, used)
    db.flush()
    db.refresh(row)
    write_down(db, "plan.locked", actor=user, project=project, target=("plan", id))
    return show(db, project, id)


def _replace(
    db: Session,
    project: UUID,
    user: UUID,
    old: Plan,
    row: Plan,
    reason: str | None,
    seen: bool,
    steps: Sequence[PlanStep],
    used: dict[UUID, list[StepVariable]],
    parts: Parts,
) -> None:
    if not reason:
        raise Problem(
            422,
            "needs_reason",
            "Give the reason for the change",
            "It is kept beside the plan, so that a reader can see why it changed.",
        )
    before, had = _steps(db, old.id), _variables(db, old.id)
    planned = {_analysis(s, had.get(s.id, [])): s.is_exploratory for s in before}
    for step in steps:
        # Without this, an analysis that was picked after a look at the data would pass as planned.
        step.is_exploratory = planned.get(_analysis(step, used.get(step.id, [])), seen)
    changes = _differences(old, row, before, had, steps, used, parts)
    if not changes:
        raise Problem(409, "nothing_changed", "This plan says the same as the locked one")
    old.superseded_at = func.now()
    db.flush()  # Only one locked plan may stand.
    db.add(
        PlanChange(
            id=new_id(),
            project_id=project,
            created_by=user,
            from_plan_id=old.id,
            to_plan_id=row.id,
            reason=reason,
            data_already_seen=seen,
            changes=changes,
        )
    )


def _differences(
    old: Plan,
    new: Plan,
    before: Sequence[PlanStep],
    had: dict[UUID, list[StepVariable]],
    after: Sequence[PlanStep],
    has: dict[UUID, list[StepVariable]],
    parts: Parts,
) -> list[str]:
    """In words, because these are what a reader of the change log sees."""
    out: list[str] = []
    if old.significance_level != new.significance_level:
        out.append(
            f"The significance level was {old.significance_level.normalize():f} and is now "
            f"{new.significance_level.normalize():f}."
        )
    if old.primary_outcome_id != new.primary_outcome_id:
        names = [
            _name(parts.get(i)) if i else "none"
            for i in (old.primary_outcome_id, new.primary_outcome_id)
        ]
        out.append(f'The main outcome was "{names[0]}" and is now "{names[1]}".')
    if old.subgroups != new.subgroups:
        was, now = ("; ".join(p.subgroups) or "none" for p in (old, new))
        out.append(f"The planned subgroups were {was} and are now {now}.")
    if (old.missing_data_approach or "") != (new.missing_data_approach or ""):
        out.append("What is done about missing answers has changed.")

    def words(step: PlanStep, used: dict[UUID, list[StepVariable]]) -> str:
        names = ", ".join(_name(parts.get(v.variable_id)) for v in used.get(step.id, []))
        objective = parts.get(step.objective_id)
        about = f'"{objective.content[:200]}"' if objective else "an objective that was removed"
        return f"{METHODS[step.method].name}{f' of {names}' if names else ''}, for {about}"

    one = {_analysis(s, had.get(s.id, [])): s for s in before}
    two = {_analysis(s, has.get(s.id, [])): s for s in after}
    out += [f"Taken out: {words(s, had)}." for key, s in one.items() if key not in two]
    out += [f"Added: {words(s, has)}." for key, s in two.items() if key not in one]
    for key in one.keys() & two.keys():
        first, second = one[key], two[key]
        same = ("rationale", "question_id", "hypothesis_id", "assumptions")
        if any(getattr(first, name) != getattr(second, name) for name in same):
            out.append(f"Explained in other words: {words(second, has)}.")
    return out
