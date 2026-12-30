"""The Rulebook: any admin prepares a school's rules, and only the owner publishes them."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter

from core.access import AsOwner, Database, FromVisitor, InHq
from modules.hq import book
from modules.hq.routes import confirm
from modules.hq.schemas import PublishRules
from modules.rule_pack import service as rules
from modules.rule_pack.schemas import (
    NewSchool,
    RuleBook,
    RuleBookList,
    SaveDraft,
    WrittenRules,
)

router = APIRouter(prefix="/api/v1/hq")
type Whose = Literal["common"] | UUID


def _id(whose: Whose) -> UUID | None:
    return None if whose == "common" else whose


@router.get("/rules")
def every_book(_: InHq, db: Database) -> RuleBookList:
    return RuleBookList(items=rules.books(db))


@router.get("/rules/{whose}")
def one_book(whose: Whose, _: InHq, db: Database) -> RuleBook:
    return rules.book(db, _id(whose))


@router.get("/rule-versions/{version_id}")
def one_version(version_id: UUID, _: InHq, db: Database) -> WrittenRules:
    return WrittenRules(rules=rules.version(db, version_id))


@router.post("/schools", status_code=201)
def add_school(body: NewSchool, me: InHq, db: Database) -> RuleBook:
    id = rules.add_school(db, body)
    book.write(db, me.user, "school_added", None, body.short_name, ("school", id))
    return rules.book(db, id)


@router.put("/rules/{whose}/draft")
def save_draft(whose: Whose, body: SaveDraft, me: InHq, db: Database) -> RuleBook:
    id = rules.save_draft(db, _id(whose), body)
    book.write(db, me.user, "rules_prepared", None, len(body.rules), ("rule_pack", id))
    return rules.book(db, _id(whose))


@router.delete("/rules/{whose}/draft/{draft_id}")
def drop_draft(whose: Whose, draft_id: UUID, me: InHq, db: Database) -> RuleBook:
    rules.drop_draft(db, _id(whose), draft_id)
    book.write(db, me.user, "rules_draft_removed", None, None, ("rule_pack", draft_id))
    return rules.book(db, _id(whose))


@router.post("/rules/{whose}/publish")
def publish(
    whose: Whose, body: PublishRules, me: AsOwner, db: Database, visitor: FromVisitor
) -> RuleBook:
    confirm(db, me, body.code, visitor)
    id, old, new = rules.publish(db, _id(whose), body.draft_id)
    book.write(db, me.user, "rules_published", old, new, ("rule_pack", id))
    return rules.book(db, _id(whose))
