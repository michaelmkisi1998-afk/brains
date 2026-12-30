from uuid import UUID

from fastapi import APIRouter

from core.access import Database, SignedIn
from core.bodies import Key, Version
from modules.analysis import service, sizes
from modules.analysis.schemas import (
    Lock,
    MethodShown,
    Plans,
    PlanShown,
    PlanText,
    Question,
    SampleSizeAsked,
    SampleSizeKept,
    SampleSizes,
    SampleSizeShown,
    StepText,
    Suggested,
)
from modules.analysis.working import Calculation
from modules.projects.service import InProject

router = APIRouter(prefix="/api/v1/projects/{project_id}")


@router.get("/analysis-methods")
def methods(project: InProject) -> list[MethodShown]:
    return service.methods()


@router.post("/analysis-methods/suggest")
def suggest(body: Question, project: InProject, db: Database) -> Suggested:
    """Which method fits these variables, and why. Nothing is saved."""
    return service.suggest(db, project.id, body)


@router.get("/analysis-plans")
def every(project: InProject, db: Database) -> Plans:
    return service.every(db, project.id)


@router.post("/analysis-plans", status_code=201)
def make(project: InProject, person: SignedIn, db: Database, key: Key = None) -> PlanShown:
    return service.make(db, project.id, person.user.id, key)


@router.get("/analysis-plans/{plan_id}")
def show(plan_id: UUID, project: InProject, db: Database) -> PlanShown:
    return service.show(db, project.id, plan_id)


@router.put("/analysis-plans/{plan_id}")
def write(
    plan_id: UUID, body: PlanText, version: Version, project: InProject, db: Database
) -> PlanShown:
    return service.write(db, project.id, plan_id, body, version)


@router.post("/analysis-plans/{plan_id}/steps", status_code=201)
def add_step(
    plan_id: UUID,
    body: StepText,
    project: InProject,
    person: SignedIn,
    db: Database,
    key: Key = None,
) -> PlanShown:
    return service.add_step(db, project.id, person.user.id, plan_id, body, key)


@router.put("/analysis-plans/{plan_id}/steps/{step_id}")
def change_step(
    plan_id: UUID,
    step_id: UUID,
    body: StepText,
    version: Version,
    project: InProject,
    person: SignedIn,
    db: Database,
) -> PlanShown:
    return service.change_step(db, project.id, person.user.id, plan_id, step_id, body, version)


@router.delete("/analysis-plans/{plan_id}/steps/{step_id}")
def remove_step(plan_id: UUID, step_id: UUID, project: InProject, db: Database) -> PlanShown:
    return service.remove_step(db, project.id, plan_id, step_id)


@router.post("/analysis-plans/{plan_id}/lock")
def lock(
    plan_id: UUID,
    body: Lock,
    version: Version,
    project: InProject,
    person: SignedIn,
    db: Database,
) -> PlanShown:
    return service.lock(db, project.id, person.user.id, plan_id, body, version)


@router.get("/sample-size")
def sizes_kept(project: InProject, db: Database) -> SampleSizes:
    return sizes.every(db, project.id)


@router.post("/sample-size/calculate")
def calculate(body: SampleSizeAsked, project: InProject) -> Calculation:
    """Shows the whole working. Nothing is saved."""
    return sizes.work_out(body.ask)


@router.post("/sample-size", status_code=201)
def keep_size(
    body: SampleSizeKept, project: InProject, person: SignedIn, db: Database, key: Key = None
) -> SampleSizeShown:
    return sizes.keep(db, project.id, person.user.id, body, key)
