"""Who may see and change a form."""

from uuid import UUID, uuid4

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError

from conftest import Boss, Browser, Researcher
from core.database import engine
from core.test_files import project
from core.test_separation import act
from modules.instruments.test_instruments import PARTS, WELLS, Bench
from modules.instruments.test_instruments import bench as bench

pytestmark = pytest.mark.database
TABLES = ("research_instruments", "instrument_versions", *PARTS)


def test_nobody_else_can_see_or_change_a_form(
    bench: Bench, browser: Browser, researcher: Researcher
) -> None:
    form = bench.saved()
    aim = bench.part("objective", "To compare wells.")
    juma = researcher(f"juma-{uuid4().hex[:8]}@example.com")
    own = Bench(juma, project(juma).removesuffix("/files"))
    mine = own.make()
    match = {"If-Match": str(form["draft"]["row_version"])}
    body = {"title": "Mine now", "definition": WELLS}
    ways = [
        *(("GET", ""), ("PUT", "/draft"), ("POST", "/draft"), ("GET", "/draft/check")),
        *(("GET", "/versions/1"), ("POST", "/versions/1/publish")),
        *(("POST", "/archive"), ("POST", "/bring-back")),
    ]
    for method, end in ways:
        sent = body if method == "PUT" else None
        # Through her study, and with her form inside his own study.
        for at in (bench.of(form), own.of(form)):
            refused = juma.request(method, at + end, headers=match, json=sent)
            assert refused.status_code == 404, (method, end)
        out = browser().request(method, bench.of(form) + end, headers=match, json=sent)
        assert out.status_code == 401
    assert own.save(mine, WELLS, serves={"source": [aim]}).status_code == 404
    assert bench.client.get(bench.of(form)).json() == form


def test_row_security_hides_and_guards_every_table(bench: Bench, researcher: Researcher) -> None:
    aim = bench.part("objective", "To compare wells.")
    bench.saved(serves={"source": [aim]})
    juma = researcher(f"other-{uuid4().hex[:8]}@example.com")
    other = UUID(project(juma).removesuffix("/files").split("/")[-1])
    for table in TABLES:
        count = text(f"SELECT count(*) FROM {table}")  # noqa: S608
        change = text(f"UPDATE {table} SET created_at = now() WHERE project_id = :p")  # noqa: S608
        with engine().connect() as c:
            assert c.execute(count).scalar_one() == 0, "No project chosen, no rows"
            act(c, None, other)
            assert c.execute(count).scalar_one() == 0
            assert c.execute(change, {"p": bench.project}).rowcount == 0
            act(c, None, bench.project)
            assert c.execute(count).scalar_one() > 0
            move = text(f"UPDATE {table} SET project_id = :o")  # noqa: S608
            with pytest.raises(DBAPIError, match="row-level security"):
                c.execute(move, {"o": other})
    add = (
        "INSERT INTO instrument_sections (id, project_id, version_id, title, position) "
        "SELECT uuidv7(), :o, :v, '{}', 9"
    )
    with engine().connect() as c:
        act(c, None, bench.project)
        version = c.execute(text("SELECT id FROM instrument_versions")).scalar_one()
        act(c, None, other)
        with pytest.raises(DBAPIError, match="fk_instrument_sections_version_id"):
            c.execute(text(add), {"o": other, "v": version})


def test_the_owner_can_only_look(bench: Bench, boss: Boss) -> None:
    form = bench.saved()
    looked = boss.client.get(f"/api/look{bench.of(form)}")
    assert (looked.status_code, looked.json()) == (200, form)
    for end in ("/archive", "/versions/1/publish", "/draft"):
        assert boss.client.post(f"/api/look{bench.of(form)}{end}").status_code in (404, 405)


def test_a_study_with_a_published_form_can_still_be_deleted_for_good(
    bench: Bench, owner: Engine
) -> None:
    aim = bench.part("objective", "To compare wells.")
    bench.publish(bench.saved(serves={"source": [aim]}))
    with owner.connect() as c:  # Never committed.
        c.execute(text("SET SESSION AUTHORIZATION brains_privacy"))
        try:
            c.execute(text("DELETE FROM projects WHERE id = :p"), {"p": bench.project})
            for table in TABLES:
                left = text(f"SELECT count(*) FROM {table} WHERE project_id = :p")  # noqa: S608
                assert c.execute(left, {"p": bench.project}).scalar_one() == 0
        finally:
            c.rollback()
            c.execute(text("RESET SESSION AUTHORIZATION"))
