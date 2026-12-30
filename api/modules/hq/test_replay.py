"""The database is put back as a backup would have it, and then learns what it missed."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Engine, text

from conftest import Boss, Post, Researcher
from core import store
from core.models import Job
from modules.hq import markers, purge, replay

pytestmark = [pytest.mark.database, pytest.mark.usefixtures("bucket")]
WHY = "Copied another thesis"
NAME = "Amina Mfano"


def _ids(researcher: Researcher, *names: str) -> dict[str, str]:
    return {n: researcher(f"{n}@example.com").get("/api/v1/me").json()["id"] for n in names}


def _rows(owner: Engine, ids: dict[str, str]) -> dict[str, tuple[str, str | None]]:
    with owner.connect() as c:
        found = c.execute(text("SELECT id::text, status, email FROM users")).all()
    known = {row[0]: (row[1], row[2]) for row in found}
    return {name: known[id] for name, id in ids.items()}


def test_after_a_restore_deleted_people_stay_deleted_and_bans_hold(
    boss: Boss,
    owner: Engine,
    post: Post,
    researcher: Researcher,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ids = _ids(researcher, "r-gone", "r-banned", "r-freed", "r-removed", "r-back", "r-admin")
    boss.do(ids["r-admin"], "sign-out")
    start = datetime.now(UTC) - timedelta(seconds=1)
    with owner.begin() as c:
        c.execute(text("UPDATE users SET is_admin = true WHERE id = :i"), {"i": ids["r-admin"]})
    for who in ("r-banned", "r-freed"):
        assert boss.do(ids[who], "ban", reason=WHY).status_code == 200
    for who in ("r-gone", "r-removed", "r-back"):
        gone = boss.do(ids[who], "remove", reason=WHY, full_name=NAME)
        assert gone.status_code == 200
    assert boss.do(ids["r-freed"], "undo-ban").status_code == 200
    assert boss.do(ids["r-back"], "undo-remove").status_code == 200
    assert boss.do(ids["r-admin"], "admin", admin=False).status_code == 200
    with owner.begin() as c:
        old = "UPDATE users SET removed_at = now() - interval '31 days' WHERE id = :i"
        c.execute(text(old), {"i": ids["r-gone"]})
    purge.purge(Job())
    post.deliver()

    names = store.names(markers.PLACE)
    assert [n.split("Z-")[1][:-37] for n in names if ids["r-gone"] in n] == ["removed", "deleted"]
    assert [n.split("Z-")[1][:-37] for n in names if ids["r-freed"] in n] == [
        "banned",
        "ban_undone",
    ]
    assert not any(word in "".join(names) for word in ("@", "Amina", "Copied"))
    assert {store.read(n, 1) for n in names} == {b""}, "The name says all"

    with owner.begin() as c:  # As the backup from before all that has it.
        c.execute(
            text(
                "UPDATE users SET status = 'active', banned_at = NULL, removed_at = NULL, "
                "email = coalesce(email, 'r-gone@example.com') WHERE id::text = ANY(:i)"
            ),
            {"i": [*ids.values()]},
        )
        c.execute(text("UPDATE users SET is_admin = true WHERE id = :i"), {"i": ids["r-admin"]})
    at = start.strftime("%Y-%m-%dT%H%M%SZ")
    assert replay.main([at]) == 0
    assert "Nothing was changed" in capsys.readouterr().out
    assert _rows(owner, ids)["r-gone"] == ("active", "r-gone@example.com")

    for _ in range(2):  # Twice does no harm.
        assert replay.main([at, "yes"]) == 0
        assert _rows(owner, ids) == {
            "r-gone": ("closed", None),
            "r-banned": ("banned", "r-banned@example.com"),
            "r-freed": ("active", "r-freed@example.com"),
            "r-removed": ("removed", "r-removed@example.com"),
            "r-back": ("active", "r-back@example.com"),
            "r-admin": ("active", "r-admin@example.com"),
        }
    with owner.connect() as c:
        admin = text("SELECT is_admin FROM users WHERE id = :i")
        assert c.execute(admin, {"i": ids["r-admin"]}).scalar_one() is False


def test_a_ban_holds_when_the_file_store_is_down(
    boss: Boss, owner: Engine, post: Post, researcher: Researcher, monkeypatch: pytest.MonkeyPatch
) -> None:
    ids = _ids(researcher, "r-anyway")

    def down(key: str, data: bytes) -> None:
        raise ConnectionError

    with monkeypatch.context() as broken:
        broken.setattr(store, "write_once", down)
        assert boss.do(ids["r-anyway"], "ban", reason=WHY).status_code == 200
        post.deliver()
        with owner.connect() as c:
            waiting = "SELECT status FROM jobs WHERE kind = 'account_marker'"
            assert c.execute(text(waiting)).scalar_one() == "queued", "It is tried again"
    assert _rows(owner, ids)["r-anyway"][0] == "banned"


def test_an_account_is_not_deleted_without_its_marker(
    boss: Boss, owner: Engine, researcher: Researcher, monkeypatch: pytest.MonkeyPatch
) -> None:
    ids = _ids(researcher, "r-later")
    boss.do(ids["r-later"], "remove", reason=WHY, full_name=NAME)
    with owner.begin() as c:
        old = "UPDATE users SET removed_at = now() - interval '31 days' WHERE id = :i"
        c.execute(text(old), {"i": ids["r-later"]})

    def down(user: UUID) -> None:
        raise ConnectionError

    monkeypatch.setattr(markers, "deleted", down)
    with pytest.raises(RuntimeError, match="1 accounts"):
        purge.purge(Job())
    assert _rows(owner, ids)["r-later"] == ("removed", "r-later@example.com")


@pytest.mark.usefixtures("boss")
def test_a_planted_marker_is_shown_and_left_out(capsys: pytest.CaptureFixture[str]) -> None:
    later = (datetime.now(UTC) + timedelta(days=1)).strftime(markers.TIME)
    now = datetime.now(UTC).strftime(markers.TIME)
    planted = (
        f"{later}-deleted-{uuid4()}",
        f"{now}-made_owner-{uuid4()}",
        f"{now}-banned-{'0' * 36}",
    )
    for name in planted:
        store.write_once(f"{markers.PLACE}{name}", b"")
    assert replay.main([datetime.now(UTC).strftime("%Y-%m-%dT%H%M%SZ"), "yes"]) == 1
    assert capsys.readouterr().err.count("left out") == 3


def test_it_needs_the_time_of_the_backup() -> None:
    assert replay.main([]) == replay.main(["newest"]) == 2
