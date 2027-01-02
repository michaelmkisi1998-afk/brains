"""HQ. Every route here needs an admin with a fresh two-step code, and some need the owner.

An action that is hard to take back asks for a new code each time.
"""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from core import jobs, two_step, virus_list
from core.access import AsOwner, Database, FromVisitor, InHq, Person, from_schedule
from core.account_schemas import Message
from core.activity import write_down
from core.problems import not_found
from modules.hq import alert, book, engine, logins, people, purge
from modules.hq.logins import Which
from modules.hq.look import View, note
from modules.hq.schemas import (
    ActionShown,
    BackupMade,
    Ban,
    Logbook,
    LoginRecords,
    PersonLines,
    PersonShown,
    Remove,
    SetAdmin,
)
from modules.projects import service as projects
from modules.projects.schemas import ProjectList, ProjectShown

router = APIRouter(prefix="/api")
PERSON = "/v1/hq/people/{person_id}"
Typed = Annotated[str, Query(max_length=200, pattern=r"^[^\x00]*$")]


def confirm(db: Database, person: Person, code: str, visitor: FromVisitor) -> None:
    """Always first. If the code is wrong, only that is saved, and nothing else has happened."""
    two_step.enter(db, person.user, person.session, code, visitor)
    # The code check may have waited while this admin was being banned. Look again.
    db.flush()
    db.refresh(person.session)
    if person.user.status != "active" or not person.user.is_admin or person.session.revoked_at:
        raise not_found()


def _shown(id: UUID, me: Person, db: Database, view: View) -> PersonShown:
    shown = people.show(db, id, view if me.user.is_owner else None)
    if shown.study:
        note(db, me.user, "user", id)  # The title of a study is part of the work.
    return shown


@router.get("/v1/hq/logins")
def every_login(
    _: InHq,
    db: Database,
    search: Typed = "",
    which: Which = "all",
    person_id: UUID | None = None,
    cursor: UUID | None = None,
    limit: int = 50,
) -> LoginRecords:
    return logins.every(db, search, which, person_id, cursor, limit)


@router.get("/v1/hq/people")
def find_people(
    me: InHq,
    db: Database,
    view: View,
    search: Typed = "",
    status: Literal["active", "banned", "removed"] | None = None,
    kind: Literal["person", "operator"] | None = None,
    cursor: UUID | None = None,
    limit: int = 50,
) -> PersonLines:
    owner = view if me.user.is_owner else None
    items, more = people.find(db, search, status, kind, cursor, limit, owner)
    if any(one.study for one in items):
        note(db, me.user, "people", me.user.id)
    return PersonLines(items=items, next=more)


@router.get(PERSON)
def show_person(person_id: UUID, me: InHq, db: Database, view: View) -> PersonShown:
    return _shown(person_id, me, db, view)


@router.get(PERSON + "/projects")
def projects_of(person_id: UUID, me: AsOwner, db: Database, view: View) -> ProjectList:
    note(db, me.user, "user", person_id)
    rows = projects.every_one_of(view, person_id)
    return ProjectList(items=[ProjectShown.model_validate(p) for p in rows], next=None)


@router.post(PERSON + "/ban")
def ban(
    person_id: UUID, body: Ban, me: InHq, db: Database, view: View, visitor: FromVisitor
) -> PersonShown:
    confirm(db, me, body.code, visitor)
    people.ban(db, me.user, person_id, body.reason, body.show_reason)
    return _shown(person_id, me, db, view)


@router.post(PERSON + "/undo-ban")
def undo_ban(person_id: UUID, me: InHq, db: Database, view: View) -> PersonShown:
    people.undo_ban(db, me.user, person_id)
    return _shown(person_id, me, db, view)


@router.post(PERSON + "/remove")
def remove(
    person_id: UUID, body: Remove, me: AsOwner, db: Database, view: View, visitor: FromVisitor
) -> PersonShown:
    confirm(db, me, body.code, visitor)
    people.remove(db, me.user, person_id, body.full_name, body.reason)
    return _shown(person_id, me, db, view)


@router.post(PERSON + "/undo-remove")
def undo_remove(person_id: UUID, me: AsOwner, db: Database, view: View) -> PersonShown:
    people.undo_remove(db, me.user, person_id)
    return _shown(person_id, me, db, view)


@router.post(PERSON + "/admin")
def set_admin(
    person_id: UUID, body: SetAdmin, me: AsOwner, db: Database, view: View, visitor: FromVisitor
) -> PersonShown:
    confirm(db, me, body.code, visitor)
    people.set_admin(db, me.user, person_id, body.admin)
    return _shown(person_id, me, db, view)


@router.post(PERSON + "/sign-out")
def sign_out(person_id: UUID, me: InHq, db: Database, view: View) -> PersonShown:
    people.sign_out(db, me.user, person_id)
    return _shown(person_id, me, db, view)


@router.post(PERSON + "/password-reset", status_code=202)
def send_reset(person_id: UUID, me: InHq, db: Database) -> Message:
    people.send_reset(db, me.user, person_id)
    return Message(message="A link to set a new password is on its way.")


@router.get("/v1/hq/logbook")
def logbook(_: InHq, db: Database, cursor: UUID | None = None, limit: int = 50) -> Logbook:
    rows, more = book.every(db, cursor, limit)
    about = {e.id: UUID(e.details["person"]) for e, _ in rows if "person" in e.details}
    ids = {id for e, _ in rows for id in (e.actor_user_id, e.target_id) if id}
    ids |= set(about.values())
    known = book.names(db, ids)
    items = [
        ActionShown(
            id=event.id,
            created_at=event.created_at,
            action=event.action,
            actor_id=event.actor_user_id,
            actor_name=known.get(event.actor_user_id) if event.actor_user_id else None,
            target_id=event.target_id,
            target_name=known.get(event.target_id) if event.target_id else None,
            person_id=about.get(event.id),
            person_name=known.get(about[event.id]) if event.id in about else None,
            details=event.details,
            reason=reason,
        )
        for event, reason in rows
    ]
    return Logbook(items=items, next=more)


@router.post("/internal/daily", dependencies=[Depends(from_schedule)])
def daily(db: Database) -> Message:
    for kind in (purge.KIND, virus_list.KIND):
        jobs.start(db, kind, {}, dedupe=kind)
    return Message(message="Started")


@router.post("/internal/alert", dependencies=[Depends(from_schedule)])
def tell_owner() -> Message:
    return Message(message=f"{alert.tell_owner()} new problems")


@router.post("/internal/backup-made", dependencies=[Depends(from_schedule)])
def backup_made(db: Database, made: BackupMade) -> Message:
    write_down(db, engine.BACKUP, actor=None, kind="system", details=made.model_dump())
    return Message(message="Written down")
