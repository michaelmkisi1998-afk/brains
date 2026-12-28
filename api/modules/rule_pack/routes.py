from typing import Literal

from fastapi import APIRouter

from core.access import Database, SignedIn
from modules.projects.service import InProject
from modules.rule_pack import service
from modules.rule_pack.schemas import (
    ChooseLevel,
    ChooseSchool,
    Kind,
    NewOwnRule,
    RulesShown,
    SchoolList,
    SchoolShown,
)

router = APIRouter(prefix="/api/v1")
RULES = "/projects/{project_id}/rules"


@router.get("/schools")
def schools(person: SignedIn, db: Database) -> SchoolList:
    return SchoolList(items=[SchoolShown.model_validate(s) for s in service.schools(db)])


@router.get(RULES)
def show(project: InProject, db: Database, kind: Kind = "proposal") -> RulesShown:
    return service.show(db, project.id, kind)


@router.put(RULES + "/school")
def choose_school(
    body: ChooseSchool,
    project: InProject,
    person: SignedIn,
    db: Database,
    kind: Kind = "proposal",
) -> RulesShown:
    service.choose_school(db, project.id, person.user.id, body.school_id)
    return service.show(db, project.id, kind)


@router.put(RULES + "/level")
def choose_level(
    body: ChooseLevel,
    project: InProject,
    person: SignedIn,
    db: Database,
    kind: Kind = "proposal",
) -> RulesShown:
    service.choose_level(db, project.id, person.user.id, body.level)
    return service.show(db, project.id, kind)


@router.post(RULES + "/accept-newer")
def accept_newer(
    project: InProject, person: SignedIn, db: Database, kind: Kind = "proposal"
) -> RulesShown:
    service.accept_newer(db, project.id, person.user.id)
    return service.show(db, project.id, kind)


@router.put(RULES + "/own/{key}")
def set_own(
    key: str,
    body: NewOwnRule,
    project: InProject,
    person: SignedIn,
    db: Database,
    kind: Kind = "proposal",
) -> RulesShown:
    service.set_own(db, project.id, person.user.id, key, body)
    return service.show(db, project.id, kind)


@router.delete(RULES + "/own/{key}")
def remove_own(
    key: str,
    project: InProject,
    person: SignedIn,
    db: Database,
    applies_to: Literal["all", "proposal", "dissertation"] = "all",
    kind: Kind = "proposal",
) -> RulesShown:
    service.remove_own(db, project.id, person.user.id, key, applies_to)
    return service.show(db, project.id, kind)
