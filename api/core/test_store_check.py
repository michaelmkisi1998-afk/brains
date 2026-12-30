import json
import subprocess
from pathlib import Path

import pytest
from botocore.exceptions import ClientError

from core import store, store_check
from core.settings import settings

ROOT = Path(__file__).parents[2]
DAY = 86400


@pytest.mark.database
@pytest.mark.usefixtures("bucket")
def test_the_store_on_this_pc_passes_and_nothing_is_left_behind() -> None:
    # One key opens everything on this PC, so only the live store can pass the last one.
    *ours, backups = store_check.check().values()
    assert (ours, backups) == ([True] * 4, False)
    assert store.stored() == set()


@pytest.mark.database
@pytest.mark.usefixtures("bucket")
def test_a_store_that_breaks_a_rule_is_noticed(monkeypatch: pytest.MonkeyPatch) -> None:
    def replaces(key: str, data: bytes) -> None:
        store._store().put_object(Bucket=settings().files_bucket, Key=key, Body=data)  # pyright: ignore[reportPrivateUsage]

    monkeypatch.setattr(store, "write_once", replaces)
    monkeypatch.setattr(settings(), "web_address", "https://not-in-the-rules.example")
    monkeypatch.setattr(store_check, "BACKUPS", settings().files_bucket)
    found = store_check.check()
    assert list(found.values()) == [False, True, True, False, False]
    assert store.stored() == set()


@pytest.mark.parametrize(
    ("code", "status", "good"),
    [("AccessDenied", 403, True), ("NoSuchBucket", 404, False), ("InternalError", 500, False)],
)
def test_only_a_clear_no_proves_that_backups_are_out_of_reach(
    monkeypatch: pytest.MonkeyPatch, code: str, status: int, good: bool
) -> None:
    class Refuses:
        def list_objects_v2(self, **_: object) -> None:
            answer = {"Error": {"Code": code}, "ResponseMetadata": {"HTTPStatusCode": status}}
            raise ClientError(answer, "ListObjectsV2")  # pyright: ignore[reportArgumentType]

    monkeypatch.setattr(store, "_store", Refuses)
    assert store_check._not_the_backups("") is good  # pyright: ignore[reportPrivateUsage]


def rules(name: str) -> list[dict[str, object]]:
    return json.loads((ROOT / "scripts" / "r2" / name).read_text(encoding="utf-8"))["rules"]


def test_no_rule_ever_touches_a_finished_file() -> None:
    """A rule without a prefix would delete every researcher's files."""
    ages = {
        "waiting/": {"condition": {"type": "Age", "maxAge": 2 * DAY}},
        "account-log/": {"condition": {"type": "Age", "maxAge": 60 * DAY}},
    }
    found = rules("files-lifecycle.json")
    assert [rule["conditions"] for rule in found] == [{"prefix": prefix} for prefix in ages]
    assert [rule["deleteObjectsTransition"] for rule in found] == [*ages.values()]


def test_what_happened_to_accounts_outlives_every_backup() -> None:
    (lock,), (backups,) = rules("files-lock.json"), rules("backups-lock.json")
    assert (lock["prefix"], lock["enabled"]) == ("account-log/", True), "Never files/"
    assert lock["condition"] == {"type": "Age", "maxAgeSeconds": 60 * DAY}
    assert backups["condition"] == {"type": "Age", "maxAgeSeconds": 30 * DAY}


def test_backups_are_locked_for_as_long_as_they_are_kept() -> None:
    (lock,), (life,) = rules("backups-lock.json"), rules("backups-lifecycle.json")
    assert (lock["prefix"], lock["enabled"]) == ("", True)
    assert lock["condition"] == {"type": "Age", "maxAgeSeconds": 30 * DAY}
    assert life["deleteObjectsTransition"] == {"condition": {"type": "Age", "maxAge": 30 * DAY}}


@pytest.mark.parametrize(
    "address", ["", "http://brains.test", "https://brains.test/", "https://localhost", "*"]
)
def test_the_rules_need_the_live_address(address: str) -> None:
    command = ["node", "scripts/r2-rules.mjs", address]
    assert subprocess.run(command, cwd=ROOT, capture_output=True, check=False).returncode == 1  # noqa: S603
