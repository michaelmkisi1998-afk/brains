"""A project's rules: the common ones, its school's over them, and its own over both."""

from datetime import datetime
from typing import cast
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.activity import write_down
from core.problems import not_found
from modules.projects.schemas import Level
from modules.projects.service import settings_of
from modules.rule_pack import rules
from modules.rule_pack.models import OwnRule, Rule, RulePack, School
from modules.rule_pack.publishing import add_school as add_school
from modules.rule_pack.publishing import book as book
from modules.rule_pack.publishing import books as books
from modules.rule_pack.publishing import drop_draft as drop_draft
from modules.rule_pack.publishing import publish as publish
from modules.rule_pack.publishing import save_draft as save_draft
from modules.rule_pack.publishing import version as version
from modules.rule_pack.rules import Marks as Marks
from modules.rule_pack.schemas import FormatRules, Kind, NewOwnRule, RulesShown, SchoolShown


def schools(db: Session) -> list[School]:
    """Those whose rules are published. One that is still being prepared is only in HQ."""
    ready = select(RulePack.institution_id).where(RulePack.status == "active")
    return list(db.scalars(select(School).where(School.id.in_(ready)).order_by(School.name)))


def _pack(db: Session, school: UUID | None, at: datetime | None = None) -> RulePack | None:
    """The version in force at that moment, or the newest."""
    query = select(RulePack).where(
        RulePack.institution_id.is_not_distinct_from(school), RulePack.status != "draft"
    )
    if at:
        query = query.where(RulePack.published_at <= at)
    return db.scalar(query.order_by(RulePack.published_at.desc()).limit(1))


def _rules(db: Session, pack: RulePack | None) -> list[Rule]:
    if not pack:
        return []
    return list(db.scalars(select(Rule).where(Rule.rule_pack_id == pack.id)))


def show(db: Session, project_id: UUID, kind: Kind) -> RulesShown:
    chosen = settings_of(db, project_id)
    school = db.get(School, chosen.institution_id) if chosen.institution_id else None
    common = _pack(db, None, chosen.rules_as_of)
    theirs = _pack(db, school.id, chosen.rules_as_of) if school else None
    newest = {_pack(db, None), _pack(db, school.id) if school else None}
    own = list(db.scalars(select(OwnRule).where(OwnRule.project_id == project_id)))
    level = cast("Level | None", chosen.qualification_level)
    return RulesShown(
        kind=kind,
        level=level,
        school=SchoolShown.model_validate(school) if school else None,
        rules=rules.in_force(_rules(db, common), _rules(db, theirs), own, kind, level),
        newer_rules=newest != {common, theirs},
    )


def mark_sheet(db: Session, project_id: UUID) -> tuple[UUID, list[rules.Marks]]:
    """The version it comes from, and the parts with their marks. A proposal uses the same one:
    only the parts that it has are marked."""
    chosen = settings_of(db, project_id)
    [found] = [r for r in show(db, project_id, "dissertation").rules if r.key == "mark_sheet"]
    pack = _pack(db, None, chosen.rules_as_of)
    if found.source == "school":
        pack = _pack(db, chosen.institution_id, chosen.rules_as_of)
    assert pack, "The common rules are always there"  # noqa: S101
    return pack.id, [rules.Marks.model_validate(m) for m in found.value]


def school_of(db: Session, pack: UUID) -> str | None:
    """Whose rules these are. Nothing for the common ones."""
    query = select(School.short_name).join(RulePack, RulePack.institution_id == School.id)
    return db.scalar(query.where(RulePack.id == pack))


def format_for(db: Session, project_id: UUID, kind: Kind) -> FormatRules:
    return rules.format_of(show(db, project_id, kind).rules)


def choose_school(db: Session, project_id: UUID, user: UUID, school_id: UUID | None) -> None:
    """Also moves the project to the newest rules, as a school's first ones may be new."""
    if school_id and not _pack(db, school_id):
        raise not_found()
    chosen = settings_of(db, project_id, lock=True)
    if chosen.institution_id == school_id:
        return
    chosen.institution_id = school_id
    chosen.rules_as_of = func.now()
    target = ("school", school_id) if school_id else None
    write_down(db, "rules.school_chosen", actor=user, project=project_id, target=target)
    db.flush()


def choose_level(db: Session, project_id: UUID, user: UUID, level: Level | None) -> None:
    """The version of the rules stays the same. Only which of them reach this project changes."""
    chosen = settings_of(db, project_id, lock=True)
    if chosen.qualification_level == level:
        return
    details = {"old": chosen.qualification_level, "new": level}
    chosen.qualification_level = level
    write_down(db, "rules.level_chosen", actor=user, project=project_id, details=details)
    db.flush()


def accept_newer(db: Session, project_id: UUID, user: UUID) -> None:
    settings_of(db, project_id, lock=True).rules_as_of = func.now()
    write_down(db, "rules.newer_accepted", actor=user, project=project_id)
    db.flush()


def _own(db: Session, project_id: UUID, key: str, applies_to: str) -> OwnRule | None:
    return db.scalar(
        select(OwnRule).where(
            OwnRule.project_id == project_id,
            OwnRule.rule_key == key,
            OwnRule.applies_to == applies_to,
        )
    )


def set_own(db: Session, project_id: UUID, user: UUID, key: str, body: NewOwnRule) -> None:
    rules.check_value(key, body.value)
    settings_of(db, project_id, lock=True)  # So two requests at once do not both add it.
    mine = _own(db, project_id, key, body.applies_to)
    if not mine:
        mine = OwnRule(
            project_id=project_id, rule_key=key, applies_to=body.applies_to, created_by=user
        )
        db.add(mine)
    mine.value, mine.reason = body.value, body.reason or None
    db.flush()
    write_down(db, "rules.own_set", actor=user, project=project_id, target=("own_rule", mine.id))


def remove_own(db: Session, project_id: UUID, user: UUID, key: str, applies_to: str) -> None:
    mine = _own(db, project_id, key, applies_to)
    if not mine:
        raise not_found()
    write_down(
        db, "rules.own_removed", actor=user, project=project_id, target=("own_rule", mine.id)
    )
    db.delete(mine)
    db.flush()
