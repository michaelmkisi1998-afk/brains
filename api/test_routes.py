"""Every address has an access check. A new one without a check fails here."""

from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute, iter_route_contexts

from conftest import Browser, Researcher
from core.access import from_phone, from_schedule, in_hq, right_password, signed_in
from core.bodies import Body
from main import app
from modules.projects.service import in_project

PUBLIC = {
    "/api/live",
    "/api/health",
    "/api/v1/auth/sign-up",
    "/api/v1/auth/confirm-email",
    "/api/v1/auth/confirm-email/resend",
    "/api/v1/auth/sign-in",
    "/api/v1/auth/password-reset",
    "/api/v1/auth/password-reset/finish",
    "/api/v1/notices",
    "/api/v1/sync/join",
}

RIGHT_PASSWORD_IS_ENOUGH = {"/api/v1/auth/two-step/enter", "/api/v1/auth/sign-out"}


def checks(dependant: Dependant) -> Iterator[Callable[..., Any] | None]:
    for child in dependant.dependencies:
        yield child.call
        yield from checks(child)


def routes() -> list[APIRoute]:
    found = [c.original_route for c in iter_route_contexts(app.routes)]
    listed = [r for r in found if isinstance(r, APIRoute)]
    addresses = {(r.path, m.lower()) for r in listed for m in r.methods or ()}
    contract = app.openapi()["paths"]
    assert addresses == {(path, method) for path, ways in contract.items() for method in ways}
    return listed


def test_every_route_has_its_check() -> None:
    assert len(routes()) > 15
    for route in routes():
        found = set(checks(route.dependant))
        if route.path in PUBLIC:
            continue
        if route.path in RIGHT_PASSWORD_IS_ENOUGH:
            assert right_password in found, route.path
            continue
        # A phone's token opens /sync and nothing else, and nothing else opens /sync.
        assert (from_phone in found) == route.path.startswith("/api/v1/sync/"), route.path
        if from_phone in found:
            assert not found & {right_password, signed_in, from_schedule}, route.path
            continue
        assert found & {signed_in, from_schedule}, route.path
        assert ("/hq" in route.path) == (in_hq in found), route.path
        assert ("{project_id}" in route.path) == (in_project in found), route.path


def test_every_body_follows_the_shared_rules() -> None:
    for route in routes():
        if route.body_field:
            kind = route.body_field.field_info.annotation
            assert isinstance(kind, type), route.path
            assert issubclass(kind, Body), route.path


@pytest.mark.database
def test_a_signed_out_visitor_and_another_person_are_refused(
    browser: Browser, researcher: Researcher
) -> None:
    amina, juma, visitor = researcher("a1@example.com"), researcher("j1@example.com"), browser()
    body = {"title": "Water", "starting_point": "topic"}
    project = amina.post("/api/v1/projects", json=body).json()["id"]
    for route in routes():
        if route.path in PUBLIC:
            continue
        address = route.path.replace("{project_id}", project)
        for method in route.methods or ():
            refused = visitor.request(method, address, json={})
            assert refused.status_code in (401, 404, 422), address
            assert refused.status_code != 422 or route.body_field, address
            if "{project_id}" in route.path:
                assert juma.request(method, address, json={}).status_code == 404, address
