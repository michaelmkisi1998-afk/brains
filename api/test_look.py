"""The owner looks at a project. Nobody else can, and looking changes nothing."""

import re
from typing import Any
from uuid import UUID

import pytest
from fastapi.routing import APIRoute, iter_route_contexts
from fastapi.testclient import TestClient
from httpx2 import Response
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

import test_plans
from conftest import Boss, Browser, Post, Researcher
from core import store
from core.database import new_id, transaction
from core.settings import settings
from main import PROJECT, app
from modules.exports import test_exports
from modules.fieldwork.field_for_tests import JPEG, ask, handset, join, sha
from modules.hq.look import look_app
from modules.references import checking
from modules.references.replies_for_tests import World
from modules.rule_pack import service as rules
from modules.solutions import service as solutions

LOOK = "/api/look"
NOT_FOR_THE_OWNER = "/api/v1/projects/{project_id}/operators/{operator_id}/phones"
"""Phones are part of an account, and that connection cannot see any accounts."""
seen = test_exports.seen
"""The export works without its sandbox."""


def routes() -> list[APIRoute]:
    found = [c.original_route for c in iter_route_contexts(look_app(PROJECT).routes)]
    return [r for r in found if isinstance(r, APIRoute)]


def test_only_reading_one_project_is_offered() -> None:
    assert len(routes()) >= 8
    for route in routes():
        assert route.methods == {"GET"}, route.path
        assert "/projects/{project_id}" in route.path


def full_project(client: TestClient, owner: Engine, post: Post) -> dict[str, str]:
    """One of everything that can be looked at: the value for each part of an address."""
    at, document, section = test_exports.written(client)
    package = test_exports.ask(client, document)["id"]
    orders = client.post(f"{at}/orders", json={"items": [{"comment": "Say more."}]}).json()
    made = client.post(f"{document}/responses").json()["id"]
    plan = test_plans.filled(client, at).locked()["id"]
    aim = {"kind": "objective", "content": "To find out why."}
    part = client.post(f"{at}/research", json=aim).json()["id"]
    project, me = UUID(at.split("/")[-1]), UUID(client.get("/api/v1/me").json()["id"])
    with transaction(project=project) as db:
        solution = solutions.start(db, project, me, "text_fix", "Too short").id
    ask = {"method": "one_proportion", "expected": 0.5, "margin": 0.05}
    size = {"ask": ask, "source": "No earlier study was found."}
    assert client.post(f"{at}/sample-size", json=size).status_code == 201
    source = client.post(f"{at}/references", json={"details": {"title": "Dry wells"}}).json()["id"]
    now = client.get(section).json()
    cite = {"id": "c1", "sources": [{"reference_id": source}]}
    runs = [{"text": "Wells are dry "}, {"text": "(Dry wells)", "cite": cite}]
    body = {"heading": now["heading"], "level": 1, "blocks": [{"kind": "paragraph", "runs": runs}]}
    done = client.put(section, json=body, headers={"If-Match": str(now["row_version"])})
    assert done.status_code == 200, done.text
    forms = f"{at}/instruments"
    guide = {"kind": "observation_checklist", "title": "The wells", "starter": True}
    form = client.post(forms, json=guide).json()["id"]
    match = {"If-Match": "1"}
    done = client.post(f"{forms}/{form}/versions/1/publish", headers=match)
    assert done.status_code == 200, done.text
    assert client.post(f"{forms}/{form}/draft").status_code == 201
    post.deliver()
    versions = client.get(f"{document}/versions").json()["items"]
    found = {
        "project_id": at.split("/")[-1],
        "document_id": document.split("/")[-1],
        "section_id": section.split("/")[-1],
        "version_id": versions[0]["id"],
        "export_id": package,
        "response_id": made,
        "part_id": part,
        "plan_id": plan,
        "instrument_id": form,
        "number": "1",
        "reference_id": source,
        "comment_id": orders["items"][0]["id"],
        "solution_id": str(solution),
        "which": "table",
        "type": "pdf",
    }
    for name, kind, media in (
        ("file_id", "original", "application/pdf"),
        ("picture_id", "media", "image/png"),
        ("photo", "field", "image/jpeg"),
    ):
        id = new_id()
        key = f"files/{found['project_id']}/{id}"
        store.write_once(key, b"data")
        row = (
            "INSERT INTO files (id, project_id, kind, storage_key, media_type, bytes, sha256, "
            "status) VALUES (:i, :p, :k, :s, :m, 4, sha256(cast(:n AS bytea)), 'clean')"
        )
        values = {"i": id, "p": found["project_id"], "k": kind, "s": key, "m": media}
        with owner.begin() as c:
            c.execute(text(row), values | {"n": name.encode()})
        found[name] = str(id)
    found |= in_the_field(client, at, owner, found.pop("photo"))
    post.deliver()
    return found


def in_the_field(client: TestClient, at: str, owner: Engine, photo: str) -> dict[str, str]:
    """An operator who sent one record with a photo."""
    form = client.post(f"{at}/instruments", json={"kind": "questionnaire", "title": "House"}).json()
    asked = {"title": {"en": "Home"}, "questions": [ask("picture", "image")]}
    draft = f"{at}/instruments/{form['id']}"
    body = {"title": "House", "definition": {"sections": [asked]}}
    saved = client.put(f"{draft}/draft", json=body, headers={"If-Match": "1"}).json()
    match = {"If-Match": str(saved["draft"]["row_version"])}
    assert client.post(f"{draft}/versions/1/publish", headers=match).status_code == 200
    operator = client.post(f"{at}/operators", json={"name": "Juma"}).json()["id"]
    given = {"instrument_id": form["id"], "number": 1}
    assert client.post(f"{at}/operators/{operator}/forms", json=given).status_code == 200
    code = client.post(f"{at}/operators/{operator}/code").json()["code"]
    phone = handset(join(code).json()["token"])
    record = phone.record({"picture": sha(JPEG)})
    assert phone.send(record)[0]["status"] == "accepted"
    with owner.begin() as c:
        link = "UPDATE submission_media SET file_id = :f WHERE submission_id = :r RETURNING id"
        media = c.execute(text(link), {"f": photo, "r": record["id"]}).scalar_one()
    wish = {"form": form["id"], "format": "csv"}
    export = client.post(f"{at}/record-exports", json=wish).json()["id"]
    found = {"operator_id": operator, "record_id": record["id"], "media_id": str(media)}
    return found | {"record_export_id": export}


def answer(got: Response) -> tuple[int, str]:
    """A link to a file is signed anew each time, so its signature and end are left out."""
    where = got.headers.get("location", "").split("?")[0]
    text = re.sub(r'X-Amz[^"]*|"expires_at":"[^"]*"', "", got.text)
    return got.status_code, text + where


@pytest.mark.database
def test_the_owner_sees_the_same_as_the_researcher_and_it_is_logged_once(
    boss: Boss,
    bucket: None,
    owner: Engine,
    post: Post,
    researcher: Researcher,
    seen: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(checking, "all_suppliers", lambda: World([]).suppliers)
    amina = researcher("looked-at@example.com")
    parts = full_project(amina, owner, post)
    project = parts["project_id"]
    me = amina.get("/api/v1/me").json()["id"]
    listed = boss.client.get(f"/api/v1/hq/people/{me}/projects").json()["items"]
    assert [p["id"] for p in listed] == [project]

    def rows() -> list[object]:
        """Everything in the database that belongs to the project."""
        with owner.connect() as c:
            tables = c.execute(
                text(
                    "SELECT table_name FROM information_schema.columns JOIN "
                    "information_schema.tables USING (table_schema, table_name) WHERE "
                    "table_schema = 'public' AND column_name = 'project_id' ORDER BY 1"
                )
            ).scalars()
            return [
                c.execute(
                    text(f"SELECT t::text FROM {t} t WHERE project_id = :p ORDER BY 1"),  # noqa: S608
                    {"p": project},
                ).all()
                for t in tables
            ]

    before = rows()
    for route in routes():
        address = route.path.format(**parts)
        theirs = amina.get(address, follow_redirects=False)
        assert theirs.status_code in (200, 307), (address, theirs.text)
        looked = boss.client.get(LOOK + address, follow_redirects=False)
        if route.path == NOT_FOR_THE_OWNER:
            assert looked.status_code == 404
            continue
        assert answer(looked) == answer(theirs), address
        assert boss.client.get(address).status_code == 404, "Only by looking"
    assert rows() == before
    with owner.connect() as c:
        logged = c.execute(
            text("SELECT target_id::text FROM audit_events WHERE action = 'hq.looked'")
        )
        found = list(logged.scalars())
        assert (found.count(project), found.count(me)) == (1, 1)
    lines = boss.client.get("/api/v1/hq/logbook").json()["items"]
    line = next(i for i in lines if i["target_id"] == project)
    assert (line["person_id"], line["person_name"]) == (me, "Amina Mfano")


@pytest.mark.database
def test_looking_really_uses_the_connection_that_cannot_write(
    boss: Boss, researcher: Researcher, monkeypatch: pytest.MonkeyPatch
) -> None:
    amina = researcher("which-role@example.com")
    body = {"title": "Maji", "starting_point": "topic"}
    project = amina.post("/api/v1/projects", json=body).json()["id"]
    roles: list[str] = []
    real = rules.show

    def show(db: Session, *rest: Any) -> object:
        roles.append(db.scalar(text("SELECT current_user")) or "")
        return real(db, *rest)

    monkeypatch.setattr(rules, "show", show)
    address = f"/api/v1/projects/{project}/rules"
    assert amina.get(address).status_code == 200
    assert boss.client.get(LOOK + address).status_code == 200
    assert roles == ["brains_app", "brains_viewer"]


@pytest.mark.database
def test_looking_at_an_export_that_is_still_being_made(
    boss: Boss, bucket: None, owner: Engine, researcher: Researcher, seen: object
) -> None:
    """The researcher's own look marks it as failed when its job is gone. The owner's must not."""
    amina = researcher("still-making@example.com")
    at, document, _ = test_exports.written(amina)
    address = f"{at}/exports/{test_exports.ask(amina, document)['id']}"
    with owner.begin() as c:
        c.execute(text("DELETE FROM jobs"))
    looked = boss.client.get(LOOK + address)
    assert (looked.status_code, looked.json()["status"]) == (200, "preparing")
    assert amina.get(address).json()["status"] == "failed"


@pytest.mark.database
def test_nobody_but_the_owner_can_look(
    boss: Boss, browser: Browser, owner: Engine, researcher: Researcher
) -> None:
    amina = researcher("private@example.com")
    body = {"title": "Siri", "starting_point": "topic"}
    project = amina.post("/api/v1/projects", json=body).json()["id"]
    helper = Boss(researcher("look-helper@example.com"), owner)
    boss.do(helper.id, "admin", admin=True)
    for route in routes():
        address = LOOK + route.path.replace("{project_id}", project)
        for part in route.param_convertors:
            address = address.replace(f"{{{part}}}", project)
        assert browser().get(address).status_code == 401, address
        for client in (amina, helper.client):
            assert client.get(address).status_code in (403, 404), address
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            assert boss.client.request(method, address, json={}).status_code in (404, 405), address
    me = amina.get("/api/v1/me").json()["id"]
    listed = f"/api/v1/hq/people/{me}/projects"
    assert helper.client.get(listed).status_code == 403
    assert amina.get(listed).status_code == 404


@pytest.mark.database
def test_the_looking_connection_cannot_write_or_read_accounts(
    boss: Boss, researcher: Researcher
) -> None:
    amina = researcher("viewer@example.com")
    body = {"title": "Before", "starting_point": "topic"}
    project = amina.post("/api/v1/projects", json=body).json()["id"]
    viewer = create_engine(settings().view_url.get_secret_value())
    try:
        with viewer.connect() as c:
            seen = "SELECT count(*) FROM project_settings"
            assert c.execute(text(seen)).scalar_one() == 0, "No project chosen, no rows"
            c.execute(text("SELECT set_config('app.project_id', :p, true)"), {"p": project})
            assert c.execute(text(seen)).scalar_one() == 1
        for sql in (
            "UPDATE projects SET title = 'After'",
            "DELETE FROM jobs",
            "SELECT email FROM users",
            "SELECT token_hash FROM sessions",
            "SELECT * FROM login_events",
        ):
            for start in ("SET TRANSACTION READ WRITE", "SELECT 1"):
                with viewer.connect() as c:
                    c.execute(text(start))
                    with pytest.raises(DBAPIError) as said:
                        c.execute(text(sql))
                assert "permission denied" in str(said.value) or "read-only" in str(said.value)
    finally:
        viewer.dispose()


def test_the_looking_app_is_the_one_that_is_served() -> None:
    assert any(getattr(r, "path", "") == LOOK for r in app.routes)
