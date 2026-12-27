from concurrent.futures import ThreadPoolExecutor
from typing import get_args
from uuid import UUID

import pytest
from sqlalchemy import Engine, func, select, update
from sqlalchemy.orm import Session

from conftest import Researcher
from core.models import User
from core.problems import Problem
from modules.projects import service
from modules.projects.models import ProjectMember
from modules.projects.schemas import StartingPoint

pytestmark = pytest.mark.database
PROJECTS = "/api/v1/projects"


def test_a_project_can_start_from_any_point(researcher: Researcher) -> None:
    client = researcher("starts@example.com")
    points = get_args(StartingPoint)
    assert len(points) == 12
    for point in points:
        body = {"title": f"From {point}", "starting_point": point}
        assert client.post(PROJECTS, json=body).status_code == 201
    first = client.get(PROJECTS, params={"limit": 7}).json()
    second = client.get(PROJECTS, params={"limit": 7, "cursor": first["next"]}).json()
    titles = [p["title"] for p in first["items"] + second["items"]]
    assert titles == [f"From {p}" for p in reversed(points)]
    assert second["next"] is None


@pytest.mark.parametrize(
    "body",
    [
        {"title": "   ", "starting_point": "topic"},
        {"title": "x" * 501, "starting_point": "topic"},
        {"title": "x", "starting_point": "supervisor"},
        {"title": "x", "starting_point": "topic", "status": "deleted"},
    ],
)
def test_a_wrong_project_is_refused(researcher: Researcher, body: dict[str, str]) -> None:
    client = researcher(f"wrong-{abs(hash(str(body)))}@example.com")
    assert client.post(PROJECTS, json=body).status_code == 422
    assert client.get(PROJECTS).json()["items"] == []


def test_the_same_request_twice_makes_one_project(researcher: Researcher) -> None:
    client = researcher("twice@example.com")
    body = {"title": "Once", "starting_point": "topic"}
    headers = {"idempotency-key": "abc"}

    def send(_: int) -> tuple[int, str]:
        got = client.post(PROJECTS, json=body, headers=headers)
        return got.status_code, got.json()["id"]

    with ThreadPoolExecutor(5) as pool:
        got = set(pool.map(send, range(5)))
    assert len(got) == 1
    assert got.pop()[0] == 201
    changed = body | {"title": "Different"}
    assert client.post(PROJECTS, json=changed, headers=headers).status_code == 409


def test_the_service_checks_members_even_without_row_security(
    owner: Engine, researcher: Researcher
) -> None:
    """The database's owner ignores row security, so only the service's own check is left."""
    mine, other = researcher("layer-mine@example.com"), researcher("layer-other@example.com")
    body = {"title": "Mine", "starting_point": "topic"}
    id = UUID(mine.post(PROJECTS, json=body).json()["id"])
    with Session(owner) as db:
        me, them = (
            db.scalars(select(User).where(User.email == f"layer-{x}@example.com")).one()
            for x in ("mine", "other")
        )
        assert service.enter(db, me, id).id == id
        with pytest.raises(Problem, match="not_found"):
            service.enter(db, them, id)
        assert service.my_projects(db, them, None, 50) == ([], None)
        for change in ({"role": "enumerator"}, {"role": "owner", "revoked_at": func.now()}):
            db.execute(update(ProjectMember).where(ProjectMember.user_id == me.id).values(change))
            with pytest.raises(Problem, match="not_found"):
                service.enter(db, me, id)
    assert other.get(f"{PROJECTS}/{id}").status_code == 404
