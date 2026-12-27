"""The checks from the database design, run as the app's own role."""

from time import sleep
from uuid import RFC_4122, UUID

import pytest
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import DBAPIError, IntegrityError, ProgrammingError

from core.database import engine, new_id

pytestmark = pytest.mark.database

WITHOUT_ROW_SECURITY = {"jobs", "audit_events"}
"""Needed across projects, so they hold IDs only (DATABASE.md 10.2)."""


def act(c: Connection, user: UUID | None = None, project: UUID | None = None) -> None:
    c.execute(
        text("SELECT set_config('app.user_id', :u, true), set_config('app.project_id', :p, true)"),
        {"u": str(user or ""), "p": str(project or "")},
    )


@pytest.fixture(scope="module")
def two(owner: Engine) -> dict[str, UUID]:
    ids = {name: new_id() for name in ("amina", "juma", "water", "maize")}
    with owner.begin() as c:
        for person, project in (("amina", "water"), ("juma", "maize")):
            values = {"u": ids[person], "p": ids[project], "e": f"{person}-sep@example.com"}
            c.execute(text("INSERT INTO users (id, email) VALUES (:u, :e)"), values)
            c.execute(
                text("INSERT INTO projects (id, title, starting_point) VALUES (:p, 'T', 'topic')"),
                values,
            )
            c.execute(
                text(
                    "INSERT INTO project_members (id, project_id, user_id, role) "
                    "VALUES (uuidv7(), :p, :u, 'owner')"
                ),
                values,
            )
            c.execute(
                text("INSERT INTO project_settings (id, project_id) VALUES (uuidv7(), :p)"), values
            )
    return ids


def seen(c: Connection, table: str) -> int:
    return c.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()  # noqa: S608


def test_nothing_is_visible_without_a_person_or_project(two: dict[str, UUID]) -> None:
    with engine().begin() as c:
        assert c.execute(text("SELECT current_user")).scalar_one() == "brains_app"
        for table in ("projects", "project_members", "project_settings"):
            assert seen(c, table) == 0, table


def test_a_person_sees_only_their_own_project(two: dict[str, UUID]) -> None:
    with engine().begin() as c:
        act(c, two["amina"])
        assert c.execute(text("SELECT id FROM projects")).scalars().all() == [two["water"]]
        assert seen(c, "project_settings") == 0, "Settings need the project to be opened"
        act(c, two["amina"], two["water"])
        found = c.execute(text("SELECT project_id FROM project_settings")).scalars().all()
        assert found == [two["water"]]


def test_a_cut_off_member_sees_nothing(owner: Engine, two: dict[str, UUID]) -> None:
    change = "UPDATE project_members SET revoked_at = {} WHERE user_id = :u"
    with owner.begin() as c:
        c.execute(text(change.format("now()")), {"u": two["juma"]})
    with engine().begin() as c:
        act(c, two["juma"])
        assert seen(c, "projects") == 0
    with owner.begin() as c:
        c.execute(text(change.format("NULL")), {"u": two["juma"]})


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE projects SET title = 'mine now' WHERE id = :other",
        "UPDATE project_settings SET language = 'sw' WHERE project_id = :other",
        "UPDATE project_members SET role = 'member' WHERE project_id = :other",
    ],
)
def test_changing_another_project_touches_nothing(two: dict[str, UUID], sql: str) -> None:
    with engine().begin() as c:
        act(c, two["amina"], two["water"])
        assert c.execute(text(sql), {"other": two["maize"]}).rowcount == 0


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO project_members (id, project_id, user_id, role) "
        "VALUES (uuidv7(), :other, :me, 'member')",
        "UPDATE project_members SET project_id = :other WHERE project_id = :mine",
        "INSERT INTO projects (id, title, starting_point) VALUES (uuidv7(), 'T', 'topic')",
    ],
)
def test_nobody_can_add_themselves_to_another_project(two: dict[str, UUID], sql: str) -> None:
    ids = {"other": two["maize"], "mine": two["water"], "me": two["amina"]}
    with engine().connect() as c:
        act(c, two["amina"], two["water"])
        with pytest.raises(ProgrammingError, match="row-level security"):
            c.execute(text(sql), {k: v for k, v in ids.items() if f":{k}" in sql})


def test_the_setting_ends_with_its_transaction(two: dict[str, UUID]) -> None:
    with engine().connect() as c:
        with c.begin():
            act(c, two["amina"], two["water"])
            assert seen(c, "projects") == 1
        with c.begin():
            assert seen(c, "projects") == 0


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE users SET is_admin = true",
        "UPDATE users SET is_owner = true",
        "INSERT INTO users (id, email, is_admin) VALUES (uuidv7(), 'x@example.com', true)",
        "DELETE FROM users",
        "UPDATE audit_events SET action = 'x'",
        "DELETE FROM audit_events",
        "UPDATE login_events SET result = 'signed_in'",
        "DELETE FROM login_events",
        "DELETE FROM projects",
        "TRUNCATE audit_events",
        "ALTER TABLE projects DISABLE ROW LEVEL SECURITY",
        "SET ROLE brains_privacy",
    ],
)
def test_what_the_app_may_never_do(owner: Engine, sql: str) -> None:
    with (
        engine().connect() as c,
        pytest.raises(ProgrammingError, match=r"permission denied|must be owner"),
    ):
        c.execute(text(sql))


def test_a_project_has_one_owner(owner: Engine, two: dict[str, UUID]) -> None:
    with owner.connect() as c, pytest.raises(IntegrityError, match="uq_project_members_p1"):
        c.execute(
            text(
                "INSERT INTO project_members (id, project_id, user_id, role) "
                "VALUES (uuidv7(), :p, :u, 'owner')"
            ),
            {"p": two["water"], "u": two["juma"]},
        )


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO users (id, email) VALUES (uuidv7(), 'CAPITAL@example.com')",
        "INSERT INTO users (id) VALUES (uuidv7())",
        "INSERT INTO users (id, email, is_owner) VALUES (uuidv7(), 'z@example.com', true)",
        "INSERT INTO jobs (id, kind, queue, status) VALUES (uuidv7(), 'x', 'quick', 'failed')",
    ],
)
def test_impossible_rows_are_refused(owner: Engine, sql: str) -> None:
    with owner.connect() as c, pytest.raises(DBAPIError, match="violates check"):
        c.execute(text(sql))


def test_every_project_table_has_row_security(owner: Engine) -> None:
    query = text("""
        SELECT c.relname, c.relrowsecurity,
          (SELECT count(*) FROM pg_policy p WHERE p.polrelid = c.oid) AS policies
        FROM pg_class c JOIN pg_attribute a ON a.attrelid = c.oid AND a.attname = 'project_id'
        WHERE c.relkind = 'r' AND c.relnamespace = 'public'::regnamespace""")
    with owner.connect() as c:
        rows = c.execute(query).all()
    open_tables = {r.relname for r in rows if not (r.relrowsecurity and r.policies)}
    assert open_tables == WITHOUT_ROW_SECURITY
    assert len(rows) >= 4


def test_every_link_has_an_index(owner: Engine) -> None:
    query = text("""
        SELECT conrelid::regclass::text || '.' || conname FROM pg_constraint k
        WHERE contype = 'f' AND confrelid <> 'users'::regclass AND NOT EXISTS (
          SELECT 1 FROM pg_index i WHERE i.indrelid = k.conrelid AND i.indkey[0] = k.conkey[1])""")
    with owner.connect() as c:
        assert c.execute(query).scalars().all() == []


def test_the_code_and_the_database_agree(owner: Engine) -> None:
    from alembic import command
    from alembic.config import Config

    command.check(Config("alembic.ini"))


def test_new_ids_are_valid_and_sort_by_time() -> None:
    first = new_id()
    sleep(0.002)
    second = new_id()
    assert first < second
    assert (first.version, first.variant) == (7, RFC_4122)
