"""What the database itself refuses, whatever the code does, and the migration."""

from collections.abc import Iterator
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.exc import DBAPIError, ProgrammingError

from conftest import NAME, OWNER_SERVER, Researcher
from core.database import engine
from core.settings import settings
from core.test_files import project
from core.test_separation import act
from modules.fieldwork.field_for_tests import JPEG, Camp, sha
from modules.fieldwork.field_for_tests import camp as camp
from modules.fieldwork.field_for_tests import tries as tries

pytestmark = pytest.mark.database
TABLES = (
    *("enumerators", "form_assignments", "submissions", "submission_identifiers"),
    *("submission_media", "submission_sync_events", "submission_reviews"),
)
FROZEN = ("submissions", "submission_identifiers", "submission_sync_events", "submission_reviews")


@pytest.fixture
def full(camp: Camp) -> Camp:
    """With a row in every table."""
    phone = camp.phone(camp.operator())
    answers = {"village": "Bahi", "head": "Neema", "picture": sha(JPEG), "odd": 1}
    record = phone.record(answers)
    phone.send(record)
    camp.do(f"records/{record['id']}/review", {"decision": "accepted", "reason": "Fine"})
    return camp


@pytest.fixture
def viewer() -> Iterator[Connection]:
    made = create_engine(settings().view_url.get_secret_value())
    with made.connect() as c:
        yield c
    made.dispose()


def seen(c: Connection, table: str) -> int:
    return c.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()  # noqa: S608


def test_row_security_hides_every_table(full: Camp, researcher: Researcher) -> None:
    juma = researcher(f"other-{uuid4().hex[:8]}@example.com")
    other = UUID(project(juma).removesuffix("/files").split("/")[-1])
    for table in TABLES:
        with engine().connect() as c:
            assert seen(c, table) == 0, "No project chosen, no rows"
            act(c, None, other)
            assert seen(c, table) == 0, table
            act(c, None, full.project)
            assert seen(c, table) > 0, table
            take = f"INSERT INTO {table} SELECT * FROM {table} LIMIT 0"  # noqa: S608
            c.execute(text(take))
    adds = {
        "enumerators": "(id, project_id, user_id, display_name) SELECT uuidv7(), :o, id, 'X' "
        "FROM users WHERE kind = 'operator' LIMIT 1",
        "submission_reviews": "(id, project_id, submission_id, decision, reason) "
        "VALUES (uuidv7(), :o, uuidv7(), 'accepted', 'x')",
    }
    for table, values in adds.items():
        with engine().connect() as c:
            act(c, None, full.project)
            with pytest.raises(ProgrammingError, match="row-level security"):
                c.execute(text(f"INSERT INTO {table} {values}"), {"o": other})


def test_no_link_can_leave_the_study(full: Camp, researcher: Researcher) -> None:
    juma = researcher(f"links-{uuid4().hex[:8]}@example.com")
    other = UUID(project(juma).removesuffix("/files").split("/")[-1])
    [(record,)] = full.run("SELECT id FROM submissions WHERE project_id = :p")
    add = (
        "INSERT INTO submission_reviews (id, project_id, submission_id, decision, reason) "
        "VALUES (uuidv7(), :o, :r, 'accepted', 'x')"
    )
    with engine().connect() as c:
        act(c, None, other)
        with pytest.raises(DBAPIError, match="fk_submission_reviews_submission_id"):
            c.execute(text(add), {"o": other, "r": record})


def test_a_record_never_changes(full: Camp) -> None:
    changes = dict.fromkeys(FROZEN, "created_at = now()")
    for table, change in changes.items():
        for sql in (f"UPDATE {table} SET {change}", f"DELETE FROM {table}"):  # noqa: S608
            with engine().connect() as c:
                act(c, None, full.project)
                with pytest.raises(ProgrammingError, match="permission denied"):
                    c.execute(text(sql))
            # Even with every right, as after a wrong GRANT in a later migration.
            with full.owner.connect() as c, pytest.raises(DBAPIError, match="cannot change"):
                c.execute(text(f"{sql} WHERE project_id = :p"), {"p": full.project})
    for column in ("answers = '{}'", "sent_sha256 = sha256('x')", "sent_text_enc = NULL"):
        with full.owner.connect() as c, pytest.raises(DBAPIError, match="cannot change"):
            c.execute(text(f"UPDATE submissions SET {column}"))  # noqa: S608
    with engine().connect() as c:
        act(c, None, full.project)
        assert c.execute(text("UPDATE submissions SET state = 'review'")).rowcount == 1
        with pytest.raises(DBAPIError, match="cannot change"):
            c.execute(text("UPDATE submission_media SET sha256 = sha256('x')"))


def test_the_database_refuses_answers_with_a_refusal(full: Camp) -> None:
    copy = (
        "INSERT INTO submissions (id, project_id, instrument_id, instrument_version_id, "
        "enumerator_id, device_id, answers, consent_given, sent_sha256, record_number) "
        "SELECT uuidv7(), project_id, instrument_id, instrument_version_id, enumerator_id, "
        "device_id, {}, false, sent_sha256, {} FROM submissions WHERE project_id = :p"
    )
    for answers, number in (("answers", "NULL"), ("'{}'", "'P1'")):
        with (
            full.owner.connect() as c,
            pytest.raises(DBAPIError, match="ck_submissions_refusal"),
        ):
            c.execute(text(copy.format(answers, number)), {"p": full.project})


def test_the_owners_look_never_reaches_a_name(full: Camp, viewer: Connection) -> None:
    c = viewer
    assert c.execute(text("SELECT current_user")).scalar_one() == "brains_viewer"
    c.rollback()
    for table in ("submissions", "submission_media", "enumerators", "submission_reviews"):
        with c.begin():
            assert c.execute(text(f"SELECT count(id) FROM {table}")).scalar_one() == 0  # noqa: S608
            act(c, None, full.project)
            assert c.execute(text(f"SELECT count(id) FROM {table}")).scalar_one() > 0  # noqa: S608
    for sql in (
        "SELECT * FROM submission_identifiers",
        "SELECT sent_text_enc FROM submissions",
        "SELECT * FROM submissions",
        "SELECT * FROM devices",
        "SELECT * FROM sessions",
        "UPDATE submissions SET state = 'new'",
    ):
        with c.begin() as t:
            act(c, None, full.project)
            with pytest.raises(DBAPIError, match=r"permission denied|read-only"):
                c.execute(text(sql))
            t.rollback()


def test_an_operator_cannot_be_given_a_password_or_become_an_admin(full: Camp) -> None:
    for change in ("password_hash = 'x'", "email = 'x@example.com'", "is_admin = true"):
        with full.owner.connect() as c, pytest.raises(DBAPIError, match="violates check"):
            c.execute(text(f"UPDATE users SET {change} WHERE kind = 'operator'"))  # noqa: S608
    with engine().connect() as c, pytest.raises(ProgrammingError, match="permission denied"):
        c.execute(text("UPDATE users SET kind = 'person'"))


@pytest.fixture
def old(monkeypatch: pytest.MonkeyPatch, owner: Engine) -> Iterator[Engine]:
    """Another empty database."""
    name = f"{NAME}_old"
    server = create_engine(f"{OWNER_SERVER}/postgres", isolation_level="AUTOCOMMIT")
    with server.connect() as c:
        c.execute(text(f"CREATE DATABASE {name}"))
    monkeypatch.setenv("BRAINS_MIGRATION_URL", f"{OWNER_SERVER}/{name}")
    made = create_engine(f"{OWNER_SERVER}/{name}")
    yield made
    made.dispose()
    with server.connect() as c:
        c.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
    server.dispose()


def test_the_migration_runs_on_a_database_that_is_in_use(old: Engine) -> None:
    from alembic import command
    from alembic.config import Config

    config = Config("alembic.ini")
    command.upgrade(config, "0020")
    ids = {"u": uuid4(), "p": uuid4(), "f": uuid4()}
    with old.begin() as c:
        for sql in (
            "INSERT INTO users (id, email) VALUES (:u, 'amina@example.com')",
            "INSERT INTO projects (id, title, starting_point) VALUES (:p, 'Water', 'topic')",
            "INSERT INTO sessions (id, user_id, token_hash, expires_at) "
            "VALUES (uuidv7(), :u, 'x', now())",
            "INSERT INTO one_time_tokens (id, user_id, purpose, token_hash, expires_at) "
            "VALUES (uuidv7(), :u, 'verify_email', 'x', now())",
            "INSERT INTO files (id, project_id, kind, storage_key, media_type, bytes, sha256, "
            "status) VALUES (:f, :p, 'original', 'files/' || CAST(:p AS text) || '/' || "
            "CAST(:f AS text), 'application/pdf', 1, sha256('x'), 'clean')",
        ):
            c.execute(text(sql), {k: v for k, v in ids.items() if f":{k}" in sql})
    command.upgrade(config, "head")
    command.check(config)
    with old.connect() as c:
        assert c.execute(text("SELECT kind FROM users")).scalar_one() == "person"
        assert c.execute(text("SELECT device_id FROM sessions")).scalar_one() is None
    command.downgrade(config, "0020")
    command.upgrade(config, "head")
    command.check(config)
    with old.connect() as c:
        assert c.execute(text("SELECT count(*) FROM files")).scalar_one() == 1
