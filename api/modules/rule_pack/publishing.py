"""Preparing a school's rules and publishing them. Published ones never change: a correction is a
new version, and a project keeps its own version until the researcher accepts the new one."""

from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from core.problems import Problem, not_found
from modules.rule_pack import rules
from modules.rule_pack.models import Rule, RulePack, School
from modules.rule_pack.schemas import (
    DraftShown,
    NewSchool,
    PublishedVersion,
    RuleBook,
    RuleBookLine,
    RuleChange,
    SaveDraft,
    SchoolShown,
    WrittenRule,
)

type Written = dict[tuple[str, str], WrittenRule]


def _hold(db: Session) -> None:
    """The loader takes the same one, so only one of them writes rules at a time."""
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext('brains rule packs'))"))


def _school(db: Session, id: UUID | None) -> School | None:
    school = db.get(School, id) if id else None
    if id and not school:
        raise not_found()
    return school


def _pack(db: Session, school: UUID | None, status: str) -> RulePack | None:
    mine = RulePack.institution_id.is_not_distinct_from(school)
    return db.scalar(select(RulePack).where(mine, RulePack.status == status))


def _written(db: Session, pack: RulePack | None) -> Written:
    if not pack:
        return {}
    found = db.scalars(select(Rule).where(Rule.rule_pack_id == pack.id))
    order = list(rules.CATEGORY)
    return {
        (r.rule_key, r.applies_to): WrittenRule(
            key=r.rule_key,
            applies_to=r.applies_to,  # pyright: ignore[reportArgumentType]
            value=r.value,
            source_url=r.source_url,
            source_page=r.source_page,
            source_words=r.source_words,
            document_year=r.document_year,
            checked_on=r.checked_on,
        )
        for r in sorted(found, key=lambda r: (order.index(r.rule_key), r.applies_to))
    }


def _changes(old: Written, new: Written) -> list[RuleChange]:
    return [
        RuleChange(key=at[0], applies_to=at[1], old=old.get(at), new=new.get(at))
        for at in dict.fromkeys([*old, *new])
        if old.get(at) != new.get(at)
    ]


def _faults(school: UUID | None, old: Written, new: Written) -> list[str]:
    """What must be put right before these rules can be published, in plain words."""
    out: list[str] = []
    if new == old:
        out.append("Nothing is different from the rules in use.")
    for (key, applies_to), rule in new.items():
        name = f"{key} ({applies_to})"
        if rule.checked_on > date.today():
            out.append(f"{name}: the day it was checked is in the future.")
        proof = {
            "the link": rule.source_url,
            "the page or section": rule.source_page,
            "the exact words": rule.source_words,
        }
        # A common rule is the usual practice of many schools, so it has no single document.
        if school and (missing := [what for what, there in proof.items() if not there]):
            out.append(f"{name}: add {', '.join(missing)}.")
    if not school:
        # Every project stands on these, so one that is gone would leave a hole.
        gone = [key for key, applies_to in old if applies_to == "all" and (key, "all") not in new]
        out += [f"{key} (all): a common rule can change but not be removed." for key in gone]
    return out


def books(db: Session) -> list[RuleBookLine]:
    packs = list(db.scalars(select(RulePack).where(RulePack.status != "retired")))
    active = {p.institution_id: p for p in packs if p.status == "active"}
    drafts = {p.institution_id for p in packs if p.status == "draft"}
    lines: list[RuleBookLine] = []
    for school in [None, *db.scalars(select(School).order_by(School.name))]:
        id = school.id if school else None
        pack = active.get(id)
        lines.append(
            RuleBookLine(
                school=SchoolShown.model_validate(school) if school else None,
                version=pack.version if pack else None,
                published_at=pack.published_at if pack else None,
                has_draft=id in drafts,
            )
        )
    return lines


def book(db: Session, school_id: UUID | None) -> RuleBook:
    school = _school(db, school_id)
    active, draft = _pack(db, school_id, "active"), _pack(db, school_id, "draft")
    old = _written(db, active)
    shown = None
    if draft:
        new = _written(db, draft)
        shown = DraftShown(
            id=draft.id,
            rules=list(new.values()),
            changes=_changes(old, new),
            faults=_faults(school_id, old, new),
        )
    versions = db.scalars(
        select(RulePack)
        .where(RulePack.institution_id.is_not_distinct_from(school_id), RulePack.status != "draft")
        .order_by(RulePack.published_at.desc())
    )
    return RuleBook(
        school=SchoolShown.model_validate(school) if school else None,
        version=active.version if active else None,
        rules=list(old.values()),
        draft=shown,
        versions=[PublishedVersion.model_validate(v) for v in versions],
        projects=db.scalar(select(func.brains_projects_following(school_id))) or 0,
    )


def version(db: Session, id: UUID) -> list[WrittenRule]:
    """An earlier version, so that it can be copied into a new draft."""
    pack = db.get(RulePack, id)
    if not pack or pack.status == "draft":
        raise not_found()
    return list(_written(db, pack).values())


def add_school(db: Session, body: NewSchool) -> UUID:
    """Researchers do not see it until its first rules are published."""
    _hold(db)
    same_short = (School.country == body.country) & (
        func.lower(School.short_name) == body.short_name.lower()
    )
    same_name = func.lower(School.name) == body.name.lower()
    if db.scalar(select(School.id).where(same_name | same_short).limit(1)):
        raise Problem(409, "school_exists", "This university is already in the Rulebook")
    school = School(**body.model_dump())
    db.add(school)
    db.flush()
    return school.id


def _the_draft(db: Session, school: UUID | None, seen: UUID | None) -> RulePack | None:
    """The draft that this person was looking at. Refused if someone has saved another since."""
    _hold(db)
    _school(db, school)
    draft = _pack(db, school, "draft")
    if (draft.id if draft else None) != seen:
        raise Problem(409, "draft_changed", "Someone else has changed this draft. Look again.")
    return draft


def save_draft(db: Session, school: UUID | None, body: SaveDraft) -> UUID:
    keys = [(r.key, r.applies_to) for r in body.rules]
    if len(set(keys)) < len(keys):
        raise Problem(422, "rule_twice", "The same rule is there twice for the same work")
    for rule in body.rules:
        rules.check_value(rule.key, rule.value)
    if old := _the_draft(db, school, body.replaces):
        db.delete(old)
        db.flush()
    made = RulePack(institution_id=school, version="draft", status="draft")
    db.add(made)
    db.flush()
    for rule in body.rules:
        row: dict[str, Any] = rule.model_dump()
        key = row.pop("key")
        db.add(Rule(rule_pack_id=made.id, rule_key=key, category=rules.CATEGORY[key], **row))
    db.flush()
    return made.id


def drop_draft(db: Session, school: UUID | None, seen: UUID) -> None:
    db.delete(_the_draft(db, school, seen))
    db.flush()


def publish(db: Session, school: UUID | None, seen: UUID) -> tuple[UUID, str | None, str]:
    """The new pack, and the old and new versions."""
    draft = _the_draft(db, school, seen)
    if not draft:
        raise not_found()
    active = _pack(db, school, "active")
    if faults := _faults(school, _written(db, active), _written(db, draft)):
        raise Problem(422, "not_ready", "These rules are not ready", " ".join(faults))
    today = datetime.now(UTC).date().isoformat()
    mine = RulePack.institution_id.is_not_distinct_from(school)
    same_day = select(func.count()).where(mine, RulePack.version.startswith(today))
    times = db.scalar(same_day) or 0
    old = active.version if active else None
    if active:
        active.status = "retired"
        db.flush()  # First, because only one may be active.
    draft.version = f"{today}.{times + 1:02}" if times else today
    draft.status = "active"
    db.flush()
    return draft.id, old, draft.version
