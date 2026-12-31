"""Deleting a researcher for good also deletes the field work, and who the operators were."""

import pytest

from core import store
from core.models import Job
from modules.fieldwork.field_for_tests import Camp
from modules.fieldwork.field_for_tests import camp as camp
from modules.fieldwork.field_for_tests import tries as tries
from modules.fieldwork.test_database import TABLES
from modules.fieldwork.test_database import full as full
from modules.hq import purge

pytestmark = [pytest.mark.database, pytest.mark.usefixtures("bucket")]


def test_a_study_with_records_can_be_deleted_for_good(full: Camp) -> None:
    """With the account of its researcher, and the names of its operators."""
    me = full.client.get("/api/v1/me").json()["id"]
    [(operator,)] = full.run("SELECT user_id FROM enumerators WHERE project_id = :p")
    full.run(
        "UPDATE users SET status = 'removed', removed_at = now() - interval '31 days' "
        "WHERE id = :i",
        i=me,
    )
    lost, other = f"files/{full.project}/lost", "files/another-project/kept"
    for key in (lost, other):  # As a job that was killed leaves it: no row knows of it.
        store.write_once(key, b"Neema")
    purge.purge(Job(kind=purge.KIND))
    assert {k for k in store.stored() if k.startswith("files/")} == {other}
    for table in (*TABLES, "projects"):
        column = "id" if table == "projects" else "project_id"
        assert full.run(f"SELECT 1 FROM {table} WHERE {column} = :p") == []  # noqa: S608
    [left] = full.run("SELECT status, full_name FROM users WHERE id = :i", i=operator)
    assert tuple(left) == ("closed", None)
    assert full.run("SELECT 1 FROM sessions WHERE user_id = :i", i=operator) == []
