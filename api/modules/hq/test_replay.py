"""The database is put back as a backup would have it, and then learns what it missed."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Engine, text

from conftest import Boss, Post, Researcher
from core import security, store
from core.models import Job
from modules.hq import markers, purge, replay

pytestmark = [pytest.mark.database, pytest.mark.usefixtures("bucket")]
WHY = "Copied another thesis"
NAME = "Amina Mfano"
LONG_AGO = (
    "UPDATE users SET status = 'removed', removed_at = now() - interval '31 days' WHERE id = :i"
)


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
    # Removed long before the backup. Their 30 days ran out after it.
    assert boss.do(ids["r-gone"], "remove", reason=WHY, full_name=NAME).status_code == 200
    with owner.begin() as c:
        c.execute(text(LONG_AGO), {"i": ids["r-gone"]})
    start = datetime.now(UTC) - timedelta(seconds=1)
    with owner.begin() as c:
        c.execute(text("UPDATE users SET is_admin = true WHERE id = :i"), {"i": ids["r-admin"]})
    for who in ("r-banned", "r-freed"):
        assert boss.do(ids[who], "ban", reason=WHY).status_code == 200
    for who in ("r-removed", "r-back"):
        gone = boss.do(ids[who], "remove", reason=WHY, full_name=NAME)
        assert gone.status_code == 200
    assert boss.do(ids["r-freed"], "undo-ban").status_code == 200
    assert boss.do(ids["r-back"], "undo-remove").status_code == 200
    assert boss.do(ids["r-admin"], "admin", admin=False).status_code == 200
    purge.purge(Job())
    post.deliver()

    names = store.names(markers.PLACE)
    said = {who: [n.split("Z-")[1].split("-")[0] for n in names if ids[who] in n] for who in ids}
    assert said["r-gone"] == ["removed", "deleted"]
    assert said["r-freed"] == ["banned", "ban_undone"]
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
        c.execute(text(LONG_AGO), {"i": ids["r-gone"]})
    at = start.strftime("%Y-%m-%dT%H%M%SZ")
    assert replay.main([at]) == 0
    assert "Nothing was changed" in capsys.readouterr().out
    assert _rows(owner, ids)["r-gone"] == ("removed", "r-gone@example.com")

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
        c.execute(text(LONG_AGO), {"i": ids["r-later"]})

    def down(user: UUID) -> None:
        raise ConnectionError

    monkeypatch.setattr(markers, "deleted", down)
    # Another test may have an account of its own waiting at the same moment.
    with pytest.raises(RuntimeError, match="not deleted yet"):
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


def _plant(action: markers.Action, id: object, at: datetime) -> None:
    """Signed, as by someone who got hold of the encryption key too."""
    store.write_once(markers.name(action, UUID(str(id)), at), b"")


def _run(back_to: timedelta) -> int:
    return replay.main([f"{datetime.now(UTC) - back_to:%Y-%m-%dT%H%M%SZ}", "yes"])


def test_the_key_for_files_is_not_enough_to_undo_a_ban_or_anything_else(
    boss: Boss, owner: Engine, researcher: Researcher, capsys: pytest.CaptureFixture[str]
) -> None:
    ids = _ids(researcher, "s-banned", "s-removed", "s-active")
    boss.do(ids["s-banned"], "ban", reason=WHY)
    boss.do(ids["s-removed"], "remove", reason=WHY, full_name=NAME)
    before = _rows(owner, ids)
    now = datetime.now(UTC)
    # A real one, whose signature they can read, but which fits no other name.
    real = markers.name("ban_undone", uuid4(), now)
    store.write_once(real, b"")
    borrowed = real.rpartition("-")[2]
    for who, action in (
        ("s-banned", "ban_undone"),
        ("s-removed", "remove_undone"),
        ("s-active", "banned"),
        ("s-active", "admin_ended"),
    ):
        says = f"{markers.PLACE}{now.strftime(markers.TIME)}-{action}-{ids[who]}"
        for end in ("", f"-{borrowed}", f"-{'0' * 64}"):
            store.write_once(says + end, b"")
    assert _run(timedelta(0)) == 1
    assert _rows(owner, ids) == before
    assert before["s-banned"][0] == "banned"
    assert before["s-removed"][0] == "removed"
    assert capsys.readouterr().err.count("left out") == 12


@pytest.mark.usefixtures("boss")
def test_a_plausible_planted_deletion_deletes_nobody(
    owner: Engine, researcher: Researcher, capsys: pytest.CaptureFixture[str]
) -> None:
    ids = _ids(researcher, "p-active", "p-removed")
    now = datetime.now(UTC)
    _plant("deleted", ids["p-active"], now)  # Its name, time and the store's own time all agree.
    _plant("removed", ids["p-removed"], now)
    _plant("deleted", ids["p-removed"], now + timedelta(milliseconds=1))
    assert _run(timedelta(0)) == 1
    assert _rows(owner, ids) == {
        "p-active": ("active", "p-active@example.com"),
        "p-removed": ("removed", "p-removed@example.com"),  # It can still be undone.
    }
    said = capsys.readouterr()
    assert all(f"NOT deleted: {id}" in said.err for id in ids.values())
    assert "2 deletions refused" in said.out


@pytest.mark.usefixtures("boss")
def test_the_store_knows_when_a_marker_was_really_written(
    owner: Engine, researcher: Researcher, capsys: pytest.CaptureFixture[str]
) -> None:
    ids = _ids(researcher, "t-gone", "t-backdated", "t-banned")
    now = datetime.now(UTC)
    with owner.begin() as c:
        c.execute(text(LONG_AGO), {"i": ids["t-gone"]})
    _plant("deleted", ids["t-gone"], now - timedelta(minutes=30))
    # Both halves of a deletion, made up today for a time that suits them.
    _plant("removed", ids["t-backdated"], now - timedelta(days=31))
    _plant("deleted", ids["t-backdated"], now)
    # An honest one may be late: its job waited until the store worked again.
    _plant("banned", ids["t-banned"], now - timedelta(minutes=30))
    assert _run(timedelta(days=32)) == 1
    states = {name: status for name, (status, _) in _rows(owner, ids).items()}
    assert states == {"t-gone": "removed", "t-backdated": "removed", "t-banned": "banned"}
    said = capsys.readouterr().err
    assert said.count("left out") == 1
    assert said.count("WARNING: written late") == 2


@pytest.mark.usefixtures("boss")
def test_a_ban_of_someone_who_joined_after_the_backup_is_named(
    owner: Engine, researcher: Researcher, capsys: pytest.CaptureFixture[str]
) -> None:
    ids = _ids(researcher, "n-banned")
    stranger, forgiven, gone = uuid4(), uuid4(), uuid4()
    now = datetime.now(UTC)
    _plant("banned", ids["n-banned"], now)
    _plant("banned", stranger, now)
    _plant("banned", forgiven, now)
    _plant("ban_undone", forgiven, now + timedelta(milliseconds=1))
    _plant("removed", gone, now)
    assert _run(timedelta(0)) == 0
    said = capsys.readouterr().out
    assert "4 no such account" in said
    assert "already done" not in said
    assert f"Banned, but not in this backup, so they can join again: {stranger}\n" in said
    assert _run(timedelta(0)) == 0
    assert "1 already done, 4 no such account" in capsys.readouterr().out


@pytest.mark.usefixtures("boss")
def test_it_stops_when_no_record_fits_the_encryption_key(
    owner: Engine,
    researcher: Researcher,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ids = _ids(researcher, "k-banned")
    _plant("banned", ids["k-banned"], datetime.now(UTC))
    with monkeypatch.context() as other:
        other.setattr(security, "_key", lambda: b"x" * 32)
        assert _run(timedelta(0)) == 1
    said = capsys.readouterr()
    assert "STOPPED" in said.err
    assert "Done" not in said.out
    assert _rows(owner, ids)["k-banned"][0] == "active"


def test_it_needs_the_time_of_the_backup() -> None:
    assert replay.main([]) == replay.main(["newest"]) == 2
