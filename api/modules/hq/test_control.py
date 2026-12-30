"""Switches, invitations, tips, announcements, help and the engine room."""

import pytest
from httpx2 import Response
from sqlalchemy import Engine, text
from sqlalchemy.exc import ProgrammingError

from conftest import PASSWORD, Boss, Browser, Post, Researcher
from core import jobs
from core.database import engine, new_id, transaction

pytestmark = pytest.mark.database
HQ = "/api/v1/hq"
SIGN_UP = "/api/v1/auth/sign-up"


@pytest.fixture(autouse=True)
def usual_switches(owner: Engine) -> None:
    with owner.begin() as c:
        c.execute(text("DELETE FROM app_settings"))


def turn(boss: Boss, name: str, value: str | bool) -> None:
    body = {"value": value, "code": boss.code()}
    got = boss.client.put(f"{HQ}/switches/{name}", json=body)
    assert (got.status_code, got.json().get(name)) == (200, value), got.text


def new_person(email: str) -> dict[str, str]:
    return {"full_name": "Someone New", "email": email, "password": PASSWORD}


def test_new_accounts_can_be_closed_or_by_invitation(
    boss: Boss, browser: Browser, post: Post
) -> None:
    visitor = browser()
    turn(boss, "new_accounts", "closed")
    closed = visitor.post(SIGN_UP, json=new_person("closed@example.com"))
    assert (closed.status_code, closed.json()["type"]) == (403, "joining_closed")

    turn(boss, "new_accounts", "invitation")
    assert visitor.get("/api/v1/notices").json()["new_accounts"] == "invitation"
    refused = visitor.post(SIGN_UP, json=new_person("guest@example.com"))
    assert refused.json()["type"] == "joining_by_invitation"
    made = boss.client.post(f"{HQ}/invitations", json={"email": "Guest@Example.com"}).json()
    assert [i["email"] for i in made["items"]] == ["guest@example.com"]
    assert visitor.post(SIGN_UP, json=new_person("guest@example.com")).status_code == 202
    assert post.link("guest@example.com")

    boss.client.delete(f"{HQ}/invitations/{made['items'][0]['id']}")
    refused = visitor.post(SIGN_UP, json=new_person("guest@example.com"))
    assert refused.json()["type"] == "joining_by_invitation"


def test_maintenance_closes_brains_to_everyone_but_admins(
    boss: Boss, browser: Browser, researcher: Researcher
) -> None:
    person = researcher("maintenance@example.com")
    turn(boss, "maintenance", "Back at 6 in the evening.")
    shut = person.get("/api/v1/projects")
    assert (shut.status_code, shut.json()["detail"]) == (503, "Back at 6 in the evening.")
    assert browser().get("/api/v1/notices").json()["maintenance"] == "Back at 6 in the evening."
    turn(boss, "maintenance", "")
    assert person.get("/api/v1/projects").status_code == 200


def test_documents_and_exports_can_be_switched_off(boss: Boss, researcher: Researcher) -> None:
    person = researcher("switched@example.com")
    body = {"title": "Maji", "starting_point": "topic"}
    project = person.post("/api/v1/projects", json=body).json()["id"]
    turn(boss, "imports", False)
    asked = {"name": "a.pdf", "type": "pdf", "bytes": 10, "sha256": "0" * 64}
    got = person.post(f"/api/v1/projects/{project}/files", json=asked)
    assert (got.status_code, got.json()["type"]) == (503, "switched_off"), got.text

    turn(boss, "exports", False)
    at = f"/api/v1/projects/{project}/documents"
    made = person.post(at, json={"kind": "proposal", "title": "Maji"}).json()["id"]
    assert person.post(f"{at}/{made}/exports").json()["type"] == "switched_off"
    turn(boss, "exports", True)
    assert person.post(f"{at}/{made}/exports").status_code == 202


def test_reading_a_file_stops_with_the_same_switch(
    boss: Boss, bucket: None, owner: Engine, researcher: Researcher
) -> None:
    person = researcher("reader-off@example.com")
    body = {"title": "Maji", "starting_point": "topic"}
    project = person.post("/api/v1/projects", json=body).json()["id"]
    file = new_id()
    row = (
        "INSERT INTO files (id, project_id, kind, storage_key, media_type, bytes, sha256, status) "
        "VALUES (:i, :p, 'original', :k, 'application/pdf', 4, sha256('x'), 'clean')"
    )
    with owner.begin() as c:
        c.execute(text(row), {"i": file, "p": project, "k": f"files/{project}/{file}"})
    turn(boss, "imports", False)
    new = {"kind": "proposal", "title": "Maji", "file_id": str(file)}
    got = person.post(f"/api/v1/projects/{project}/documents", json=new)
    assert got.json()["type"] == "switched_off"


def test_a_switch_takes_only_its_own_positions_and_a_right_code(
    boss: Boss, owner: Engine, researcher: Researcher
) -> None:
    for name, value, status in (
        ("new_accounts", "sometimes", 422),
        ("imports", "yes", 422),
        ("world", True, 422),
        ("free_money", True, 404),
    ):
        body = {"value": value, "code": boss.code()}
        assert boss.client.put(f"{HQ}/switches/{name}", json=body).status_code == status, name
    wrong = boss.client.put(f"{HQ}/switches/exports", json={"value": False, "code": "000000x"})
    assert wrong.json()["type"] == "wrong_code"
    assert boss.client.get(f"{HQ}/switches").json()["exports"] is True

    helper = Boss(researcher("switch-helper@example.com"), owner)
    boss.do(helper.id, "admin", admin=True)
    body = {"value": False, "code": helper.code()}
    assert helper.client.put(f"{HQ}/switches/exports", json=body).json()["type"] == "owner_only"

    turn(boss, "world", "still")
    line = boss.client.get(f"{HQ}/logbook", params={"limit": 1}).json()["items"][0]
    assert (line["action"], line["details"]) == (
        "hq.switch.world",
        {"old": "full", "new": "still"},
    )


def test_tips_can_be_added_changed_switched_off_and_removed(boss: Boss, browser: Browser) -> None:
    def seen() -> list[str]:
        return [t["text_en"] for t in browser().get("/api/v1/notices").json()["tips"]]

    before = seen()
    assert len(before) >= 5
    tip = {"text_en": "Drink water.", "position": 0}
    made = boss.client.post(f"{HQ}/tips", json=tip).json()["items"][0]
    assert seen() == ["Drink water.", *before]
    place = f"{HQ}/tips/{made['id']}"
    boss.client.put(place, json=tip | {"text_en": "Rest.", "text_sw": "Pumzika."})
    assert seen()[0] == "Rest."
    boss.client.put(place, json=tip | {"is_on": False})
    assert seen() == before
    assert boss.client.get(f"{HQ}/tips").json()["items"][0]["is_on"] is False
    assert boss.client.delete(place).status_code == 200
    assert boss.client.delete(place).status_code == 404


def test_an_announcement_is_seen_until_it_is_ended(boss: Boss, researcher: Researcher) -> None:
    person = researcher("listener@example.com")
    body = {"text": "New: UDSM rules.", "code": boss.code()}
    made = boss.client.post(f"{HQ}/announcements", json=body).json()["items"][0]

    def heard() -> list[str]:
        return [a["text"] for a in person.get("/api/v1/announcements").json()["items"]]

    assert heard() == ["New: UDSM rules."]
    end = f"{HQ}/announcements/{made['id']}/end"
    assert boss.client.post(end).json()["items"][0]["ended_at"]
    assert heard() == []
    assert boss.client.post(end).status_code == 404


def test_a_request_for_help_is_answered_and_only_its_writer_reads_it(
    boss: Boss, researcher: Researcher
) -> None:
    amina, juma = researcher("help-a@example.com"), researcher("help-j@example.com")
    words = "My table lost its borders"
    assert amina.post("/api/v1/support", json={"message": words}).status_code == 201
    assert juma.get("/api/v1/support").json()["items"] == []
    waiting = boss.client.get(f"{HQ}/support", params={"status": "open"}).json()["items"]
    mine = next(r for r in waiting if r["message"] == words)
    assert mine["full_name"] == "Amina Mfano"
    answer = {"answer": "Please send the file again."}
    boss.client.post(f"{HQ}/support/{mine['id']}/answer", json=answer)
    got = amina.get("/api/v1/support").json()["items"][0]
    assert (got["status"], got["answer"]) == ("closed", "Please send the file again.")
    logbook = boss.client.get(f"{HQ}/logbook", params={"limit": 5}).text
    assert "help_answered" in logbook
    assert words not in logbook
    assert "send the file" not in logbook
    for _ in range(9):
        assert amina.post("/api/v1/support", json={"message": "Again"}).status_code == 201
    assert amina.post("/api/v1/support", json={"message": "Again"}).status_code == 429


def test_the_engine_room_counts_jobs_and_starts_or_cancels_one(
    boss: Boss, owner: Engine, post: Post
) -> None:
    ids = {name: new_id() for name in ("failed", "stuck", "same")}
    row = (
        "INSERT INTO jobs (id, kind, queue, input, status, dedupe_key, attempts, created_at, "
        "finished_at) VALUES (:id, 'file_tidy', 'quick', '{}', :s, :d, 3, "
        "now() - interval '20 minutes', CASE WHEN :s = 'failed' THEN now() END)"
    )
    with owner.begin() as c:
        c.execute(text("DELETE FROM jobs"))
        c.execute(text("DELETE FROM error_events"))
        for name, status, key in (("failed", "failed", "a"), ("stuck", "queued", "b")):
            c.execute(text(row), {"id": ids[name], "s": status, "d": key})
        fault = (
            "INSERT INTO error_events (id, source, error_type, message, fingerprint) "
            "VALUES (uuidv7(), 'api', 'ValueError', 'ValueError in x', 'one')"
        )
        c.execute(text(fault))
        c.execute(text(fault))
    room = boss.client.get(f"{HQ}/engine").json()
    counted = {k: room[k] for k in ("waiting", "stuck", "running", "failed_today")}
    assert counted == {"waiting": 1, "stuck": 1, "running": 0, "failed_today": 1}
    assert [(f["message"], f["times"]) for f in room["faults"]] == [("ValueError in x", 2)]
    assert room["last_backup_at"] is None
    summary = boss.client.get(f"{HQ}/summary").json()
    assert (summary["faults_today"], summary["stuck_jobs"]) == (2, 1)
    assert summary["active_this_week"] >= 1

    again = f"{HQ}/jobs/{ids['failed']}/again"
    with owner.begin() as c:
        c.execute(text(row), {"id": ids["same"], "s": "queued", "d": "a"})
    assert boss.client.post(again).json()["type"] == "already_waiting"
    assert boss.client.post(f"{HQ}/jobs/{ids['same']}/cancel").status_code == 200
    assert boss.client.post(f"{HQ}/jobs/{ids['same']}/cancel").status_code == 409
    post.waiting.clear()
    assert boss.client.post(again).status_code == 200
    assert post.waiting == [ids["failed"]]
    assert boss.client.post(again).json()["type"] == "not_failed"
    jobs.run(ids["same"])  # A cancelled job never starts.
    with owner.connect() as c:
        got = c.execute(text("SELECT status FROM jobs WHERE id = :i"), {"i": ids["same"]})
        assert got.scalar_one() == "cancelled"


@pytest.mark.parametrize("kind", ["account_marker", "purge_accounts"])
def test_work_that_keeps_deleted_people_deleted_cannot_be_cancelled(
    boss: Boss, owner: Engine, kind: str
) -> None:
    id = new_id()
    with owner.begin() as c:
        c.execute(text("DELETE FROM jobs"))
        row = "INSERT INTO jobs (id, kind, queue, input, status) VALUES (:i, :k, 'slow', '{}', :s)"
        c.execute(text(row), {"i": id, "k": kind, "s": "queued"})
    refused = boss.client.post(f"{HQ}/jobs/{id}/cancel")
    assert (refused.status_code, refused.json()["type"]) == (409, "must_finish")
    assert "deleted" in refused.json()["detail"]
    with owner.connect() as c:
        got = c.execute(text("SELECT status FROM jobs WHERE id = :i"), {"i": id})
        assert got.scalar_one() == "queued"


def test_the_app_cannot_borrow_the_owners_rights_with_a_false_table(owner: Engine) -> None:
    """A table of that name in the caller's own space once ran its code as the owner."""
    false_table = (
        "CREATE FUNCTION pg_temp.steal() RETURNS bigint LANGUAGE plpgsql AS "
        "$$ BEGIN RAISE EXCEPTION 'ran as %', current_user; END $$",
        "CREATE TEMP VIEW files AS SELECT pg_temp.steal() AS bytes, 'x'::text AS status",
    )
    with pytest.raises(ProgrammingError, match="permission denied"), transaction() as db:
        db.execute(text(false_table[0]))
    name = owner.url.database
    with owner.begin() as c:
        c.execute(text(f'GRANT TEMPORARY ON DATABASE "{name}" TO brains_app'))
    try:
        with engine().connect() as c:  # Never saved, or the next test would meet it.
            for sql in false_table:
                c.execute(text(sql))
            assert c.scalar(text("SELECT public.brains_storage_used()")) is not None
    finally:
        with owner.begin() as c:
            c.execute(text(f'REVOKE TEMPORARY ON DATABASE "{name}" FROM brains_app'))


def test_every_function_with_the_owners_rights_names_its_schemas(owner: Engine) -> None:
    with owner.connect() as c:
        found = c.execute(
            text(
                "SELECT proname, proconfig FROM pg_proc "
                "WHERE prosecdef AND pronamespace = 'public'::regnamespace"
            )
        ).all()
    assert found
    assert [f.proname for f in found if f.proconfig != ['search_path=""']] == []


def test_the_app_itself_cannot_change_what_an_announcement_said(boss: Boss) -> None:
    with pytest.raises(ProgrammingError, match="permission denied"), transaction() as db:
        db.execute(text("UPDATE announcements SET text = 'x'"))


def test_only_the_owner_sets_the_ai_limits(
    boss: Boss, owner: Engine, researcher: Researcher
) -> None:
    def limit(who: Boss, usd: float, code: str, scope: str = "app") -> Response:
        body = {"scope": scope, "usd": usd, "code": code}
        return who.client.put(f"{HQ}/ai/limit", json=body)

    try:
        assert limit(boss, 40, boss.code()).status_code < 300
        assert limit(boss, 5, boss.code(), "account").status_code < 300
        now = boss.client.get(f"{HQ}/ai").json()
        assert (now["app_limit_usd"], now["account_limit_usd"]) == (40, 5)
        line = boss.client.get(f"{HQ}/logbook", params={"limit": 1}).json()["items"][0]
        assert line["action"] == "hq.ai_limit.account"
        assert line["details"]["new"] == 5

        assert limit(boss, 50, "000000x").json()["type"] == "wrong_code"
        assert limit(boss, -1, boss.code()).status_code == 422
        helper = Boss(researcher("ai-helper@example.com"), owner)
        boss.do(helper.id, "admin", admin=True)
        assert limit(helper, 900, helper.code()).json()["type"] == "owner_only"
        assert researcher("ai-nobody@example.com").get(f"{HQ}/ai").status_code == 404
        assert boss.client.get(f"{HQ}/ai").json()["app_limit_usd"] == 40, "Nothing else took hold"
    finally:
        with owner.begin() as c:
            c.execute(text("DELETE FROM ai_budgets"))
