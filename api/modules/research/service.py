"""The study as data: its parts, how they depend on each other, and what a change affects.

`from` depends on `to`. When a part changes, everything that depends on it is marked as out of
date. Nothing else is changed: the researcher looks at each and decides.
"""

from collections.abc import Iterable, Sequence
from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from core import stale
from core.activity import write_down
from core.database import new_id
from core.models import StaleMark
from core.problems import Problem, changed_elsewhere, not_found
from core.repeats import once
from modules.documents import service as documents
from modules.research.models import (
    Component,
    ComponentVersion,
    Hypothesis,
    Link,
    Method,
    Objective,
    Question,
    SectionComponent,
    Variable,
)
from modules.research.schemas import (
    Affected,
    ComponentShown,
    ComponentText,
    Details,
    FoundPart,
    FoundParts,
    Gap,
    HypothesisDetails,
    LinkShown,
    MarkShown,
    MethodDetails,
    NewComponent,
    NewLink,
    ObjectiveDetails,
    OperationMap,
    QuestionDetails,
    Relation,
    VariableDetails,
)
from modules.solutions import service as solutions
from modules.solutions.service import Now, Wanted

MOST = 500
"""Parts of one study. More than this is not a study that a person can follow."""

_Typed = Objective | Question | Hypothesis | Variable | Method
TYPED: dict[str, tuple[type[_Typed], type[Details]]] = {
    "objective": (Objective, ObjectiveDetails),
    "question": (Question, QuestionDetails),
    "hypothesis": (Hypothesis, HypothesisDetails),
    "variable": (Variable, VariableDetails),
    **dict.fromkeys(
        ("design", "sampling", "collection_method", "population", "study_area"),
        (Method, MethodDetails),
    ),
}
POINTERS: dict[str, tuple[str, Relation]] = {
    "general_objective_id": ("objective", "supports"),
    "objective_id": ("objective", "answers"),
    "question_id": ("question", "tests"),
}


# Reading


def _all(db: Session, project: UUID, *, lock: bool = False) -> dict[UUID, Component]:
    query = select(Component).where(Component.project_id == project)
    query = query.where(Component.status != "removed")
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    order = (Component.kind, Component.position, Component.id)
    return {c.id: c for c in db.scalars(query.order_by(*order))}


def _details(db: Session, project: UUID) -> dict[UUID, dict[str, Any]]:
    out: dict[UUID, dict[str, Any]] = {}
    for table, shape in dict(TYPED.values()).items():
        for row in db.scalars(select(table).where(table.project_id == project)):
            values = {name: getattr(row, name) for name in shape.model_fields}
            out[row.id] = shape.model_validate(values).model_dump(mode="json")
    return out


def _sections_of(db: Session, project: UUID) -> dict[UUID, list[UUID]]:
    out: dict[UUID, list[UUID]] = {}
    query = select(SectionComponent).where(SectionComponent.project_id == project)
    for row in db.scalars(query.order_by(SectionComponent.id)):
        out.setdefault(row.component_id, []).append(row.section_id)
    return out


def every(db: Session, project: UUID) -> list[ComponentShown]:
    details, places = _details(db, project), _sections_of(db, project)
    return [
        ComponentShown.model_validate(c).model_copy(
            update={"details": details.get(c.id, {}), "section_ids": places.get(c.id, [])}
        )
        for c in _all(db, project).values()
    ]


def changed_since(db: Session, project: UUID, ids: Iterable[UUID], moment: datetime) -> set[UUID]:
    """Those of these parts whose words or details were changed after this moment."""
    query = select(ComponentVersion.component_id).where(ComponentVersion.project_id == project)
    query = query.where(ComponentVersion.component_id.in_(list(ids)))
    return set(db.scalars(query.where(ComponentVersion.created_at > moment)))


def links(db: Session, project: UUID, parts: Sequence[ComponentShown]) -> list[LinkShown]:
    here = {p.id: p for p in parts}
    out = [
        LinkShown(
            id=None,
            from_id=p.id,
            to_id=UUID(p.details[name]),
            relation=relation,
            status="confirmed" if p.status == "confirmed" else "suggested",
        )
        for p in parts
        for name, (_, relation) in POINTERS.items()
        if p.details.get(name) and UUID(p.details[name]) in here
    ]
    query = select(Link).where(Link.project_id == project).order_by(Link.id)
    for row in db.scalars(query):
        if row.from_component_id in here and row.to_component_id in here:
            out.append(
                LinkShown.model_validate(
                    {
                        "id": row.id,
                        "from_id": row.from_component_id,
                        "to_id": row.to_component_id,
                        "relation": row.relation,
                        "status": row.status,
                    }
                )
            )
    return out


def gaps(parts: Sequence[ComponentShown], joined: Sequence[LinkShown]) -> list[Gap]:
    """Worked out from the facts, with no AI."""
    kinds = {p.id: p.kind for p in parts}
    into = {(link.to_id, kinds[link.from_id]) for link in joined}
    sure = {(x.from_id, kinds[x.to_id]) for x in joined if x.status == "confirmed"}
    out: list[Gap] = []
    if not parts:
        return out
    if not any(p.kind == "problem_statement" for p in parts):
        out.append(Gap(component_id=None, kind="no_problem"))
    if not any(p.kind == "research_gap" for p in parts):
        out.append(Gap(component_id=None, kind="no_gap"))
    objectives = [p for p in parts if p.kind == "objective"]
    if not any(p.details.get("scope") == "general" for p in objectives):
        out.append(Gap(component_id=None, kind="no_general_objective"))
    for p in parts:
        if p.kind == "objective" and p.details.get("scope") == "specific":
            if not {(p.id, "question"), (p.id, "hypothesis")} & into:
                out.append(Gap(component_id=p.id, kind="objective_without_question"))
            if (p.id, "analysis_note") not in into:
                out.append(Gap(component_id=p.id, kind="objective_without_analysis"))
        elif p.kind == "question" and not (
            p.details.get("objective_id") or (p.id, "objective") in sure
        ):
            out.append(Gap(component_id=p.id, kind="question_without_objective"))
        elif p.kind == "hypothesis" and not (
            p.details.get("question_id")
            or p.details.get("objective_id")
            or {(p.id, "question"), (p.id, "objective")} & sure
        ):
            out.append(Gap(component_id=p.id, kind="hypothesis_without_question"))
        elif p.kind == "variable" and not p.details.get("operational_definition"):
            out.append(Gap(component_id=p.id, kind="variable_without_definition"))
    return out


def _short(text: str) -> str:
    return text if len(text) <= 80 else text[:79].rsplit(" ", 1)[0] + "…"


def _marks(db: Session, project: UUID, parts: Sequence[ComponentShown]) -> list[MarkShown]:
    rows: list[StaleMark] = stale.every(db, project)
    names = {p.id: p.label or _short(p.content) for p in parts}
    ids = [r.target_id for r in rows if r.target_kind == "section"]
    sections = documents.find_sections(db, project, ids)
    names |= {id: s.heading or "The first pages" for id, s in sections.items()}
    return [
        MarkShown.model_validate(
            {
                "target_kind": r.target_kind,
                "target_id": r.target_id,
                "document_id": sections[r.target_id].document_id
                if r.target_id in sections
                else None,
                "name": names[r.target_id],
                "cause_id": r.cause_id,
                "cause_name": names.get(r.cause_id, ""),
            }
        )
        for r in rows
        if r.target_id in names
    ]


def operation_map(db: Session, project: UUID) -> OperationMap:
    parts = every(db, project)
    joined = links(db, project, parts)
    return OperationMap(
        components=parts,
        links=joined,
        gaps=gaps(parts, joined),
        out_of_date=_marks(db, project, parts),
    )


def _depend_on(id: UUID, joined: Iterable[LinkShown]) -> list[UUID]:
    """Everything that stands on this part, however many steps away. Safe with a circle."""
    after: dict[UUID, list[UUID]] = {}
    for link in joined:
        after.setdefault(link.to_id, []).append(link.from_id)
    found, waiting = [id], [id]
    while waiting:
        for one in after.get(waiting.pop(), []):
            if one not in found:
                found.append(one)
                waiting.append(one)
    return found[1:]


def affected(db: Session, project: UUID, id: UUID) -> Affected:
    parts = {p.id: p for p in every(db, project)}
    if id not in parts:
        raise not_found()
    ids = _depend_on(id, links(db, project, list(parts.values())))
    places = {s for part in (id, *ids) for s in parts[part].section_ids}
    found = documents.find_sections(db, project, places)
    ordered = sorted(found.values(), key=lambda s: (s.document_id, s.position))
    return Affected(
        components=[parts[i] for i in ids],
        sections=[(s.id, s.heading or "The first pages") for s in ordered],
    )


# Changing


def _hold(db: Session, project: UUID) -> None:
    """One change to a study's parts at a time, so that numbers and names stay single."""
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(f"parts:{project}", 0))))


def _find(db: Session, project: UUID, id: UUID) -> Component:
    query = select(Component).where(Component.project_id == project, Component.id == id)
    query = query.where(Component.status != "removed")
    if found := db.scalar(query.with_for_update().execution_options(populate_existing=True)):
        return found
    raise not_found()


def _checked(db: Session, project: UUID, kind: str, id: UUID, raw: dict[str, Any]) -> Details:
    if kind not in TYPED:
        if raw:
            raise Problem(422, "not_valid", "This part has no such details")
        return Details()
    try:
        details = TYPED[kind][1].model_validate(raw)
    except ValidationError as error:
        why = str(error.errors()[0]["msg"])
        raise Problem(422, "not_valid", "Something is missing", why) from error
    for name, (wanted, _) in POINTERS.items():
        if to := getattr(details, name, None):
            other = _all(db, project).get(to)
            if not other or other.kind != wanted or to == id:
                raise not_found()
    if isinstance(details, ObjectiveDetails) and details.scope == "general":
        details.general_objective_id = None
    if isinstance(details, VariableDetails):
        same = select(Variable.id).where(Variable.project_id == project, Variable.id != id)
        if db.scalar(same.where(func.lower(Variable.name) == details.name.lower())):
            raise Problem(409, "same_name", "There is already a variable with this name")
    return details


def _keep_details(
    db: Session, project: UUID, user: UUID, part: Component, details: Details
) -> None:
    if part.kind not in TYPED:
        return
    table = TYPED[part.kind][0]
    values = details.model_dump()
    row = db.scalar(select(table).where(table.project_id == project, table.id == part.id))
    if not row:
        row = table(id=part.id, project_id=project, kind=part.kind, created_by=user)
        db.add(row)
    for name, value in values.items():
        setattr(row, name, value)


def _place(db: Session, project: UUID, user: UUID, section: UUID, part: UUID) -> None:
    row = {"id": new_id(), "project_id": project, "created_by": user}
    row |= {"section_id": section, "component_id": part}
    db.execute(insert(SectionComponent).values(row).on_conflict_do_nothing())


def _new(
    db: Session,
    project: UUID,
    user: UUID,
    kind: str,
    content: str,
    details: Details,
    status: str,
    **more: Any,
) -> Component:
    last = select(func.max(Component.position)).where(Component.project_id == project)
    part = Component(
        id=more.pop("id", None) or new_id(),
        project_id=project,
        created_by=user,
        kind=kind,
        content=content,
        status=status,
        position=(db.scalar(last.where(Component.kind == kind)) or 0) + 1,
        **more,
    )
    db.add(part)
    db.flush()
    _keep_details(db, project, user, part, details)
    db.flush()
    return part


def _one_title(db: Session, project: UUID, id: UUID) -> None:
    query = select(Component.id).where(Component.project_id == project, Component.id != id)
    if db.scalar(query.where(Component.kind == "title", Component.status == "confirmed")):
        raise Problem(409, "one_title", "This study already has a title", "", "Change that one.")


def add(
    db: Session, project: UUID, user: UUID, body: NewComponent, key: str | None = None
) -> ComponentShown:
    id = new_id()
    if first := once(db, user, f"research.add:{project}", key, body, id):
        return _shown(db, project, first)
    _hold(db, project)
    if len(_all(db, project)) >= MOST:
        raise Problem(409, "too_many_parts", "This study has too many parts")
    details = _checked(db, project, body.kind, id, body.details)
    if body.kind == "title":
        _one_title(db, project, id)
    if body.section_id and not documents.find_sections(db, project, [body.section_id]):
        raise not_found()
    _new(
        db,
        project,
        user,
        body.kind,
        body.content,
        details,
        "confirmed",
        id=id,
        label=body.label,
        source_section_id=body.section_id,
    )
    if body.section_id:
        _place(db, project, user, body.section_id, id)
    write_down(db, "part.added", actor=user, project=project, target=("component", id))
    db.flush()
    return _shown(db, project, id)


def _shown(db: Session, project: UUID, id: UUID) -> ComponentShown:
    db.expire_all()
    for part in every(db, project):
        if part.id == id:
            return part
    raise not_found()


def _set(
    db: Session,
    project: UUID,
    user: UUID,
    part: Component,
    content: str,
    details: Details,
    proposal: UUID | None = None,
) -> bool:
    """Keeps the old wording, and marks what depends on this part. False if nothing changed."""
    old = _details(db, project).get(part.id, {})
    if part.content == content and old == details.model_dump(mode="json"):
        return False
    db.add(
        ComponentVersion(
            id=new_id(),
            project_id=project,
            component_id=part.id,
            version=part.version,
            content=part.content,
            details=old,
            proposal_id=proposal,
            created_by=user,
        )
    )
    part.content, part.version = content, part.version + 1
    _keep_details(db, project, user, part, details)
    db.flush()
    reached = affected(db, project, part.id)
    targets: list[stale.Target] = []
    for other in reached.components:
        targets.append(("component", other.id))
    for section, _ in reached.sections:
        targets.append(("section", section))
    stale.mark(db, project, user, targets, ("component", part.id))
    return True


def change(
    db: Session, project: UUID, user: UUID, id: UUID, body: ComponentText, version: int
) -> ComponentShown:
    """`version` is the one the researcher was looking at."""
    _hold(db, project)
    part = _find(db, project, id)
    if part.version != version:
        raise changed_elsewhere()
    raw = _details(db, project).get(id, {}) if body.details is None else body.details
    details = _checked(db, project, part.kind, id, raw)
    if part.kind == "title":
        _one_title(db, project, id)
    if _set(db, project, user, part, body.content, details):
        write_down(db, "part.changed", actor=user, project=project, target=("component", id))
    part.status = "confirmed"  # The researcher has written it, so it is no longer a guess.
    db.flush()
    return _shown(db, project, id)


def confirm(db: Session, project: UUID, user: UUID, id: UUID) -> ComponentShown:
    _hold(db, project)
    part = _find(db, project, id)
    if part.kind == "title":
        _one_title(db, project, id)
    part.status = "confirmed"
    db.flush()
    write_down(db, "part.confirmed", actor=user, project=project, target=("component", id))
    return _shown(db, project, id)


def remove(db: Session, project: UUID, user: UUID, id: UUID) -> None:
    """It stays in the database, but leaves the map. What pointed at it then points at nothing."""
    _hold(db, project)
    part = _find(db, project, id)
    part.status = "removed"
    for table, shape in dict(TYPED.values()).items():
        for name in POINTERS.keys() & shape.model_fields.keys():
            rows = select(table).where(table.project_id == project)
            for row in db.scalars(rows.where(getattr(table, name) == id)):
                setattr(row, name, None)
    if part.kind == "variable" and (row := db.get(Variable, id)):
        row.name = f"{row.name[:400]} (removed {id})"  # So that the name can be used again.
    db.flush()
    write_down(db, "part.removed", actor=user, project=project, target=("component", id))


def join(db: Session, project: UUID, user: UUID, body: NewLink) -> None:
    _hold(db, project)
    parts = _all(db, project)
    if body.from_id not in parts or body.to_id not in parts or body.from_id == body.to_id:
        raise not_found()
    row = {"id": new_id(), "project_id": project, "created_by": user, "relation": body.relation}
    row |= {"from_component_id": body.from_id, "to_component_id": body.to_id}
    added = insert(Link).values(**row, status="confirmed")
    names = ["from_component_id", "to_component_id", "relation"]
    db.execute(added.on_conflict_do_update(index_elements=names, set_={"status": "confirmed"}))


def part_ways(db: Session, project: UUID, id: UUID) -> None:
    gone = delete(Link).where(Link.project_id == project, Link.id == id).returning(Link.id)
    if not db.scalar(gone):
        raise not_found()


def looked(db: Session, project: UUID, kind: str, id: UUID) -> None:
    """The researcher has checked this against the change, and it is right as it is."""
    if not stale.clear(db, project, [(kind, id)]):  # pyright: ignore[reportArgumentType]
        raise not_found()


# What the AI read


def _words(text: str) -> str:
    return " ".join(text.lower().split())


def keep_found(db: Session, project: UUID, user: UUID, found: FoundParts) -> None:
    """Adds what is new as suggestions. What the researcher confirmed or corrected stays."""
    _hold(db, project)
    here = _all(db, project)
    known = {(c.kind, _words(c.content)): c.id for c in here.values()}
    singles = {c.kind: c.id for c in here.values() if c.kind in ("title", "abstract")}
    taken = {v.lower() for v in db.scalars(select(Variable.name).filter_by(project_id=project))}
    ids: dict[str, UUID] = {}
    places = documents.find_sections(db, project, {UUID(p.section_id) for p in found.parts})
    for part in found.parts:
        same = known.get((part.kind, _words(part.content))) or singles.get(part.kind)
        if same:
            ids[part.key] = same
            continue
        if len(here) + len(ids) >= MOST or part.key in ids or not part.content.strip():
            continue
        name = (part.name or "").strip()[:500]
        if part.kind == "variable" and (not name or name.lower() in taken):
            continue
        taken.add(name.lower())
        section = places.get(UUID(part.section_id))
        made = _new(
            db,
            project,
            user,
            part.kind,
            part.content.strip()[:10_000],
            _guessed(part, name),
            "suggested",
            source_section_id=section.id if section else None,
            source_page=section.source_page if section else None,
            source_excerpt=part.quote[:500],
        )
        ids[part.key] = made.id
        known[part.kind, _words(part.content)] = made.id
        if part.kind in ("title", "abstract"):
            singles[part.kind] = made.id
        if section:
            _place(db, project, user, section.id, made.id)
    _keep_links(db, project, user, found, ids)
    for place in found.sections:
        for section in documents.find_sections(db, project, [UUID(place.section_id)]).values():
            for key in place.keys:
                if key in ids:
                    _place(db, project, user, section.id, ids[key])
    db.flush()


def _guessed(part: FoundPart, name: str) -> Details:
    if part.kind == "objective":
        return ObjectiveDetails(scope=part.scope or "specific")
    if part.kind == "variable":
        return VariableDetails(
            name=name,
            role=part.role or "descriptive",
            measurement=part.measurement,
            operational_definition=(part.definition or "").strip()[:10_000] or None,
        )
    return TYPED[part.kind][1]() if part.kind in TYPED else Details()


def _keep_links(
    db: Session, project: UUID, user: UUID, found: FoundParts, ids: dict[str, UUID]
) -> None:
    """A question's objective is part of the question. Every other link is a row of its own."""
    parts = _all(db, project)
    general = [
        r.id
        for r in db.scalars(select(Objective).filter_by(project_id=project, scope="general"))
        if r.id in parts
    ]
    for link in found.links:
        a, b = ids.get(link.from_key), ids.get(link.to_key)
        if not a or not b or a == b or a not in parts or b not in parts:
            continue
        name = {"objective": "objective_id", "question": "question_id"}.get(parts[b].kind, "")
        if parts[a].kind == parts[b].kind == "objective":
            name = "general_objective_id"
        typed = TYPED.get(parts[a].kind)
        if typed and name in typed[1].model_fields:
            row = db.get(typed[0], a)
            fits = name != "general_objective_id" or (b in general and a not in general)
            if not row or not fits or getattr(row, name) is not None:
                continue
            if parts[a].status != "confirmed":
                setattr(row, name, b)
                continue
            # The researcher has confirmed this part, so it is only a suggestion beside it.
            link = link.model_copy(update={"relation": POINTERS[name][1]})
        new = {"id": new_id(), "project_id": project, "created_by": user}
        new |= {"from_component_id": a, "to_component_id": b, "relation": link.relation}
        db.execute(insert(Link).values(new).on_conflict_do_nothing())
    if len(general) == 1:
        for row in db.scalars(select(Objective).filter_by(project_id=project, scope="specific")):
            if row.id in parts and parts[row.id].status != "confirmed":
                row.general_objective_id = row.general_objective_id or general[0]


# As a target of a solution


def _read(db: Session, project: UUID, ids: Sequence[UUID], lock: bool) -> dict[UUID, Now]:
    if lock:
        _hold(db, project)
    details, parts = _details(db, project), _all(db, project, lock=lock)
    return {
        id: Now(
            parts[id].label or _short(parts[id].content),
            parts[id].version,
            {"content": parts[id].content, "details": details.get(id, {})},
        )
        for id in ids
        if id in parts
    }


def _write(
    db: Session, project: UUID, user: UUID, proposal: UUID, changes: Sequence[Wanted]
) -> None:
    for change in changes:
        part = _find(db, project, change.target)
        details = _checked(db, project, part.kind, part.id, change.content["details"])
        _set(db, project, user, part, change.content["content"], details, proposal)
        part.status = "confirmed"
    db.flush()


def _clean(db: Session, project: UUID, after: dict[str, Any]) -> dict[str, Any]:
    try:
        body = ComponentText.model_validate(after)
    except ValidationError as error:
        raise Problem(422, "not_valid", "This text cannot be saved") from error
    return {"content": body.content, "details": body.details or {}}


solutions.register("component", _read, _write, _clean)
