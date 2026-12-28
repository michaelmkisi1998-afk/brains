"""The owner looks at a researcher's project, exactly as the researcher sees it.

The project routes that only read are served a second time under /api/look, on a connection
that can read but never write. So a new page of a later phase can be looked at without more code,
and a table that was not opened to that connection stays closed (migration 0012).
"""

from collections.abc import Generator
from functools import lru_cache
from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.routing import APIRoute
from sqlalchemy import Engine, create_engine, func, select
from sqlalchemy.orm import Session
from starlette.routing import BaseRoute

from core.access import Database, Person, as_owner, in_hq, open_database, right_password, signed_in
from core.database import transaction, work_as
from core.models import AuditEvent, User
from core.problems import not_found
from core.requests import answer_errors
from core.settings import settings
from modules.hq import book
from modules.projects import service as projects
from modules.projects.service import Project, in_project

AGAIN = func.make_interval(0, 0, 0, 0, 0, 30)
"""One line in the Logbook covers half an hour for the same project or person."""


@lru_cache
def _engine() -> Engine:
    return create_engine(
        settings().view_url.get_secret_value(),
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={"prepare_threshold": None},
    )


def view() -> Generator[Session]:
    with Session(_engine(), expire_on_commit=False) as db, db.begin():
        db.info["look_only"] = True
        yield db


View = Annotated[Session, Depends(view, scope="function")]


def _owner_looks(project_id: UUID, request: Request) -> Person:
    """Checked on the usual connection, because the other one cannot see any accounts."""
    with transaction() as db:
        return as_owner(in_hq(signed_in(right_password(request, db), db)))


def note(db: Session, owner: User, kind: str, id: UUID, person: UUID | None = None) -> None:
    """Each look is in the Logbook."""
    same = (AuditEvent.actor_user_id == owner.id, AuditEvent.target_id == id)
    recent = (AuditEvent.action == "hq.looked", AuditEvent.created_at > func.now() - AGAIN)
    if db.scalar(select(AuditEvent.id).where(*same, *recent).limit(1)) is None:
        book.write(db, owner, "looked", None, None, (kind, id), person)


def looked_at(
    project_id: UUID, owner: Annotated[Person, Depends(_owner_looks)], db: Database
) -> Project:
    """Here "Database" is the connection that cannot write, the same one that the route gets."""
    work_as(db, project=project_id)
    project = projects.any_one(db, project_id)
    if not project:
        raise not_found()
    with transaction() as writing:
        note(writing, owner.user, "project", project_id, projects.owner_of(db, project_id))
    return project


def _never() -> NoReturn:
    raise not_found()


def look_app(routers: list[APIRouter]) -> FastAPI:
    """The routes that read one project, with the three checks replaced."""
    made = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    made.dependency_overrides = {
        in_project: looked_at,
        open_database: view,
        # A route that acts for the person themselves has no meaning here.
        signed_in: _never,
    }
    for router in routers:
        only: list[BaseRoute] = [
            r for r in router.routes if isinstance(r, APIRoute) and _reads_a_project(r)
        ]
        made.include_router(APIRouter(routes=only))
    answer_errors(made, record=False)
    return made


def _reads_a_project(route: APIRoute) -> bool:
    return route.methods == {"GET"} and "/projects/{project_id}" in route.path
