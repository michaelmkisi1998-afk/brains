"""The checks from the database design, run as the app's own role."""

from time import sleep
from uuid import RFC_4122, UUID

import pytest
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import DBAPIError, IntegrityError, ProgrammingError

from core.database import engine, new_id

pytestmark = pytest.mark.database

WITHOUT_ROW_SECURITY = {"jobs", "audit_events", "ai_calls"}
"""Needed across projects, so they hold IDs only (DATABASE.md 10.2)."""


def act(c: Connection, user: UUID | None = None, project: UUID | None = None) -> None:
    c.execute(
        text("SELECT set_config('app.user_id', :u, true), set_config('app.project_id', :p, true)"),
        {"u": str(user or ""), "p": str(project or "")},
    )


def add_file(c: Connection, project: UUID, status: str = "clean", **other: object) -> UUID:
    id = new_id()
    row = {"key": f"files/{project}/{id}", "sha": id.bytes * 2, "size": 1, "why": None} | other
    c.execute(
        text(
            "INSERT INTO files (id, project_id, kind, storage_key, media_type, bytes, sha256, "
            "status, reject_reason) "
            "VALUES (:i, :p, 'original', :key, 'application/pdf', :size, :sha, :s, :why)"
        ),
        {"i": id, "p": project, "s": status, **row},
    )
    return id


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
            ids[f"{project}_file"] = add_file(c, ids[project])
    return ids


def seen(c: Connection, table: str) -> int:
    return c.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()  # noqa: S608


def test_nothing_is_visible_without_a_person_or_project(two: dict[str, UUID]) -> None:
    with engine().begin() as c:
        assert c.execute(text("SELECT current_user")).scalar_one() == "brains_app"
        for table in ("projects", "project_members", "project_settings", "files"):
            assert seen(c, table) == 0, table


def test_a_person_sees_only_their_own_project(two: dict[str, UUID]) -> None:
    with engine().begin() as c:
        act(c, two["amina"])
        assert c.execute(text("SELECT id FROM projects")).scalars().all() == [two["water"]]
        assert seen(c, "project_settings") == 0, "Settings need the project to be opened"
        act(c, two["amina"], two["water"])
        for table in ("project_settings", "files"):
            found = c.execute(text(f"SELECT project_id FROM {table}")).scalars().all()  # noqa: S608
            assert found == [two["water"]], table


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
        "UPDATE files SET status = 'purged' WHERE project_id = :other",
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
        "INSERT INTO files (id, project_id, kind, storage_key, media_type, bytes, sha256) "
        "VALUES (uuidv7(), :other, 'original', 'waiting/x', 'x', 1, sha256('x'))",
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
        "DELETE FROM files",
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


@pytest.mark.parametrize("status", ["clean", "rejected", "purged"])
@pytest.mark.parametrize(
    "change", ["storage_key = 'files/x'", "sha256 = sha256('x')", "bytes = 2", "media_type = 'x'"]
)
def test_a_finished_file_cannot_change(two: dict[str, UUID], status: str, change: str) -> None:
    with engine().connect() as c:
        act(c, two["amina"], two["water"])
        id = add_file(c, two["water"], status, why="A reason")
        with pytest.raises(DBAPIError, match="final and cannot change"):
            c.execute(text(f"UPDATE files SET {change} WHERE id = :i"), {"i": id})  # noqa: S608


def test_a_refused_file_can_never_be_called_clean(two: dict[str, UUID]) -> None:
    with engine().connect() as c:
        act(c, two["amina"], two["water"])
        id = add_file(c, two["water"], "rejected", why="A virus", key="waiting/x")
        with pytest.raises(DBAPIError, match="cannot go from rejected to clean"):
            c.execute(text("UPDATE files SET status = 'clean' WHERE id = :i"), {"i": id})


@pytest.mark.parametrize(
    ("before", "after"),
    [
        *(("rejected", "scanning"), ("clean", "scanning"), ("purged", "scanning")),
        *(("clean", "rejected"), ("purged", "clean"), ("waiting", "clean"), ("waiting", "purged")),
    ],
)
def test_a_file_never_goes_back(two: dict[str, UUID], before: str, after: str) -> None:
    """Going back to scanning would unlock the row, and then anything could be called clean."""
    with engine().connect() as c:
        act(c, two["amina"], two["water"])
        id = add_file(c, two["water"], before, why="x")
        with pytest.raises(DBAPIError, match=f"cannot go from {before} to {after}"):
            c.execute(text("UPDATE files SET status = :s WHERE id = :i"), {"i": id, "s": after})


def test_a_clean_file_points_at_its_own_place(two: dict[str, UUID]) -> None:
    with engine().connect() as c:
        act(c, two["amina"], two["water"])
        id = add_file(c, two["water"], "scanning")
        change = text("UPDATE files SET status = 'clean', storage_key = :k WHERE id = :i")
        with pytest.raises(IntegrityError, match="ck_files_clean_place"):
            c.execute(change, {"i": id, "k": f"files/{two['maize']}/{id}"})


def test_an_unfinished_file_can_change_and_a_clean_one_can_be_purged(two: dict[str, UUID]) -> None:
    with engine().connect() as c:
        act(c, two["amina"], two["water"])
        waiting = add_file(c, two["water"], "waiting")
        clean = add_file(c, two["water"], "clean")
        change = "UPDATE files SET {} WHERE id = :i"
        assert c.execute(text(change.format("bytes = 2")), {"i": waiting}).rowcount == 1
        assert c.execute(text(change.format("status = 'purged'")), {"i": clean}).rowcount == 1


@pytest.mark.parametrize(
    ("status", "other", "rule"),
    [
        ("clean", {"sha": b"short"}, "ck_files_sha256"),
        ("clean", {"size": -1}, "ck_files_bytes"),
        ("rejected", {}, "ck_files_reason"),
        ("fine", {}, "ck_files_status"),
    ],
)
def test_impossible_files_are_refused(
    owner: Engine, two: dict[str, UUID], status: str, other: dict[str, object], rule: str
) -> None:
    with owner.connect() as c, pytest.raises(IntegrityError, match=rule):
        add_file(c, two["water"], status, **other)


def test_the_same_bytes_are_kept_once_but_may_be_sent_again_after_a_refusal(
    two: dict[str, UUID],
) -> None:
    same = {"sha": b"s" * 32, "why": "A reason"}
    with engine().connect() as c:
        act(c, two["amina"], two["water"])
        for status in ("rejected", "purged", "rejected", "clean"):
            add_file(c, two["water"], status, **same)
        with pytest.raises(IntegrityError, match="uq_files_p1"):
            add_file(c, two["water"], "waiting", **same)


def test_a_link_inside_a_project_cannot_point_at_another_projects_file(
    owner: Engine, two: dict[str, UUID]
) -> None:
    with owner.connect() as c:  # Never committed.
        c.execute(
            text(
                "CREATE TABLE uses_a_file (project_id uuid, file_id uuid, "
                "FOREIGN KEY (project_id, file_id) REFERENCES files (project_id, id))"
            )
        )
        add = text("INSERT INTO uses_a_file VALUES (:p, :f)")
        c.execute(add, {"p": two["water"], "f": two["water_file"]})
        with pytest.raises(IntegrityError):
            c.execute(add, {"p": two["water"], "f": two["maize_file"]})


@pytest.mark.parametrize("role", ["brains_owner", "brains_privacy"])
def test_only_the_privacy_role_can_delete_a_project_with_finished_files(
    owner: Engine, two: dict[str, UUID], role: str
) -> None:
    drop = text("DELETE FROM projects WHERE id = :p")
    with owner.connect() as c:  # Never committed.
        c.execute(text(f"SET SESSION AUTHORIZATION {role}"))
        try:
            if role == "brains_privacy":
                assert c.execute(drop, {"p": two["maize"]}).rowcount == 1
                left = "SELECT count(*) FROM files WHERE project_id = :p"
                assert c.execute(text(left), {"p": two["maize"]}).scalar_one() == 0
            else:
                with pytest.raises(DBAPIError, match="final and cannot change"):
                    c.execute(drop, {"p": two["maize"]})
        finally:
            c.rollback()
            c.execute(text("RESET SESSION AUTHORIZATION"))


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
    assert len(rows) >= 5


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
