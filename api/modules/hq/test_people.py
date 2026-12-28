"""Ban, remove, undo, and who may do what. Codes come from a phone app that each boss has."""

from collections.abc import Iterator
from datetime import UTC, datetime
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from pyotp.totp import TOTP
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import ProgrammingError

from conftest import OWNER_URL, PASSWORD, Browser, Post, Researcher
from core import store
from core.database import engine, new_id
from core.owner import mark_owner
from core.settings import settings

pytestmark = pytest.mark.database
PEOPLE = "/api/v1/hq/people"
SIGN_IN = "/api/v1/auth/sign-in"
WHY = "Copied another thesis"


class Boss:
    """The owner or an admin. Gives a new code each time, as the phone does every 30 seconds."""

    def __init__(self, client: TestClient, owner: Engine) -> None:
        self.client, self.database = client, owner
        self.id = client.get("/api/v1/me").json()["id"]
        secret = client.post("/api/v1/auth/two-step/start", json={"password": PASSWORD}).json()[
            "secret"
        ]
        self.phone = TOTP(secret)
        code = {"code": self.phone.now()}
        assert client.post("/api/v1/auth/two-step/turn-on", json=code).status_code == 200

    def code(self) -> str:
        with self.database.begin() as c:
            c.execute(text("UPDATE users SET totp_last_step = 0 WHERE id = :i"), {"i": self.id})
        return self.phone.now()

    def do(self, person: str, action: str, **body: object) -> Response:
        needs_code = action in ("ban", "remove", "admin")
        body |= {"code": self.code()} if needs_code else {}
        kept = {"json": body} if body else {}
        return self.client.post(f"{PEOPLE}/{person}/{action}", **kept)  # pyright: ignore[reportArgumentType]


@pytest.fixture
def boss(owner: Engine, researcher: Researcher) -> Iterator[Boss]:
    with owner.begin() as c:
        c.execute(text("UPDATE users SET is_owner = false, is_admin = false"))
        c.execute(text("DELETE FROM login_events"))
    email = f"boss-{datetime.now(UTC).timestamp()}@example.com"
    made = Boss(researcher(email), owner)
    mark_owner(OWNER_URL, email)
    yield made
    with owner.begin() as c:
        c.execute(text("UPDATE users SET is_owner = false, is_admin = false"))


def id_of(client: TestClient) -> str:
    return client.get("/api/v1/me").json()["id"]


def enter(client: TestClient, email: str, password: str = PASSWORD) -> Response:
    return client.post(SIGN_IN, json={"email": email, "password": password})


def test_a_ban_cuts_the_person_off_everywhere_until_it_is_undone(
    boss: Boss, browser: Browser, post: Post, researcher: Researcher
) -> None:
    email = "hq-banned@example.com"
    phone, laptop = researcher(email), browser()
    assert enter(laptop, email).status_code == 200
    project = phone.post("/api/v1/projects", json={"title": "Maji", "starting_point": "topic"})
    id = id_of(phone)
    phone.post("/api/v1/auth/password-reset", json={"email": email})
    old_link = post.link(email)

    shown = boss.do(id, "ban", reason=WHY).json()
    assert (shown["status"], shown["ban_reason"], shown["open_sessions"]) == ("banned", WHY, 0)
    for device in (phone, laptop):
        assert device.get("/api/v1/me").status_code == 401
    refused = enter(browser(), email)
    assert (refused.status_code, refused.json()["type"]) == (403, "banned")
    assert WHY not in refused.text, "The reason is told only if the admin chose that"
    assert enter(browser(), email, "a wrong password").json()["type"] == "wrong_sign_in"

    sent = len(post.sent)
    laptop.post("/api/v1/auth/password-reset", json={"email": email})
    post.deliver()
    assert len(post.sent) == sent
    new = {"token": old_link, "password": "another-long-password"}
    assert laptop.post("/api/v1/auth/password-reset/finish", json=new).status_code == 410
    assert boss.do(id, "password-reset").status_code == 409

    assert boss.do(id, "undo-ban").json()["status"] == "active"
    assert enter(phone, email).status_code == 200, "With the old password"
    assert phone.get(f"/api/v1/projects/{project.json()['id']}").json()["title"] == "Maji"


def test_the_reason_is_told_if_the_admin_chose_that(
    boss: Boss, browser: Browser, researcher: Researcher
) -> None:
    email = "told-why@example.com"
    boss.do(id_of(researcher(email)), "ban", reason=WHY, show_reason=True)
    assert WHY in enter(browser(), email).json()["detail"]


def test_a_banned_person_cannot_join_again_with_that_email_or_device(
    boss: Boss, browser: Browser, post: Post, researcher: Researcher
) -> None:
    email = "again@example.com"
    phone, other = researcher(email), browser()
    enter(other, email, "wrong password")  # A stranger, whose device must stay free.
    id = id_of(phone)
    boss.do(id, "ban", reason=WHY)
    body = {"full_name": "Someone New", "email": "again-2@example.com", "password": PASSWORD}
    sign_up = "/api/v1/auth/sign-up"
    assert phone.post(sign_up, json=body).json()["type"] == "device_blocked"

    sent = len(post.sent)
    assert other.post(sign_up, json=body | {"email": email}).status_code == 202
    post.deliver()
    assert len(post.sent) == sent, "The answer looks the same, but no email is sent"
    assert enter(other, email).json()["type"] == "banned"
    assert other.post(sign_up, json=body).json()["type"] == "device_blocked", "Used just now"

    boss.do(id, "undo-ban")
    assert phone.post(sign_up, json=body).status_code == 202


def test_remove_can_be_undone_and_brings_an_older_ban_back(
    boss: Boss, browser: Browser, researcher: Researcher
) -> None:
    email = "removed@example.com"
    client = researcher(email)
    id = id_of(client)
    assert boss.do(id, "remove", reason=WHY, full_name="Juma").json()["type"] == "wrong_name"
    assert client.get("/api/v1/me").status_code == 200
    shown = boss.do(id, "remove", reason=WHY, full_name=" amina  mfano ").json()
    assert shown["status"] == "removed"
    gone = datetime.fromisoformat(shown["gone_at"]) - datetime.fromisoformat(shown["removed_at"])
    assert gone.days == 30
    assert client.get("/api/v1/me").status_code == 401
    assert enter(browser(), email).json()["type"] == "wrong_sign_in"
    assert boss.do(id, "ban", reason=WHY).status_code == 409
    assert boss.do(id, "undo-remove").json()["status"] == "active"
    assert enter(client, email).status_code == 200

    boss.do(id, "ban", reason=WHY)
    boss.do(id, "remove", reason=WHY, full_name="Amina Mfano")
    back = boss.do(id, "undo-remove").json()
    assert (back["status"], back["ban_reason"]) == ("banned", WHY)


def test_an_admin_can_ban_but_not_touch_the_owner_admins_or_removals(
    boss: Boss, owner: Engine, researcher: Researcher
) -> None:
    helper = Boss(researcher("helper@example.com"), owner)
    second = Boss(researcher("second@example.com"), owner)
    person = id_of(researcher("someone@example.com"))
    assert helper.client.get(PEOPLE).status_code == 404
    assert boss.do(person, "admin", admin=True).json()["type"] == "not_ready"
    for one in (helper, second):
        assert boss.do(one.id, "admin", admin=True).json()["is_admin"] is True

    assert helper.do(person, "ban", reason=WHY).json()["status"] == "banned"
    assert helper.do(person, "undo-ban").json()["status"] == "active"
    name = {"reason": WHY, "full_name": "Amina Mfano"}
    for action, body in (("remove", name), ("undo-remove", {}), ("admin", {"admin": True})):
        assert helper.do(person, action, **body).json()["type"] == "owner_only", action
    for action, body in (("ban", {"reason": WHY}), ("undo-ban", {}), ("sign-out", {})):
        assert helper.do(second.id, action, **body).json()["type"] == "owner_only", action
        assert helper.do(boss.id, action, **body).json()["type"] == "last_owner", action
        assert helper.do(helper.id, action, **body).json()["type"] == "yourself", action
    for action, body in (("ban", {"reason": WHY}), ("remove", name), ("admin", {"admin": False})):
        assert boss.do(boss.id, action, **body).json()["type"] == "last_owner", action

    assert boss.do(helper.id, "admin", admin=False).json()["is_admin"] is False
    assert helper.client.get(PEOPLE).status_code == 404


def test_a_wrong_code_changes_nothing(boss: Boss, researcher: Researcher) -> None:
    person = researcher("safe@example.com")
    id = id_of(person)
    for action, body in (
        ("ban", {"reason": WHY}),
        ("remove", {"reason": WHY, "full_name": "Amina Mfano"}),
        ("admin", {"admin": True}),
    ):
        got = boss.client.post(f"{PEOPLE}/{id}/{action}", json={**body, "code": "000000x"})
        assert got.json()["type"] == "wrong_code", action
    assert person.get("/api/v1/me").status_code == 200


def test_every_action_is_in_the_logbook_with_old_and_new(
    boss: Boss, researcher: Researcher
) -> None:
    id = id_of(researcher("in-the-book@example.com"))
    boss.do(id, "ban", reason=WHY)
    boss.do(id, "undo-ban")
    boss.do(id, "sign-out")
    boss.do(id, "remove", reason="Asked for it", full_name="Amina Mfano")
    book = "/api/v1/hq/logbook"
    lines = boss.client.get(book, params={"limit": 4}).json()
    assert [
        (i["action"], i["details"]["old"], i["details"]["new"], i["reason"]) for i in lines["items"]
    ] == [
        ("hq.removed", "active", "removed", "Asked for it"),
        ("hq.signed_out", None, None, None),
        ("hq.ban_undone", "banned", "active", None),
        ("hq.banned", "active", "banned", WHY),
    ]
    assert {(i["actor_id"], i["target_id"], i["target_name"]) for i in lines["items"]} == {
        (boss.id, id, "Amina Mfano")
    }
    first = boss.client.get(book, params={"limit": 1}).json()
    second = boss.client.get(book, params={"limit": 1, "cursor": first["next"]}).json()
    assert [i["id"] for i in first["items"] + second["items"]] == [
        i["id"] for i in lines["items"][:2]
    ]


def test_people_and_logins_can_be_found(
    boss: Boss, browser: Browser, researcher: Researcher
) -> None:
    email = "find_me%@example.com"
    client = researcher(email)
    id = id_of(client)
    enter(browser(), email, "wrong password")

    def people(**query: str) -> list[str]:
        return [p["id"] for p in boss.client.get(PEOPLE, params=query).json()["items"]]

    assert people(search="FIND_ME%") == [id]
    assert people(search="find-me") == [], '"_" finds only itself'
    assert id not in people(status="banned")

    def logins(**query: str) -> list[tuple[str, str]]:
        got = boss.client.get("/api/v1/hq/logins", params={"search": email, **query})
        assert PASSWORD not in got.text
        return [(i["result"], i["full_name"]) for i in got.json()["items"]]

    assert logins() == [("wrong_password", "Amina Mfano"), ("signed_in", "Amina Mfano")]
    assert logins(which="failed") == [("wrong_password", "Amina Mfano")]
    assert logins(which="now") == [("signed_in", "Amina Mfano")]
    client.post("/api/v1/auth/sign-out")
    assert logins(which="now") == []


def test_after_30_days_the_account_and_its_work_are_gone(
    boss: Boss, bucket: None, owner: Engine, post: Post, researcher: Researcher
) -> None:
    kept, gone = researcher("kept@example.com"), researcher("gone@example.com")
    places: dict[str, UUID] = {}
    files: dict[str, UUID] = {}
    for name, client in (("kept", kept), ("gone", gone)):
        body = {"title": name, "starting_point": "topic"}
        places[name] = UUID(client.post("/api/v1/projects", json=body).json()["id"])
        files[name] = new_id()
        store.write_once(f"files/{places[name]}/{files[name]}", b"data")
        with owner.begin() as c:
            c.execute(
                text(
                    "INSERT INTO files (id, project_id, kind, storage_key, media_type, bytes, "
                    "sha256, status) VALUES (:i, :p, 'original', :k, 'application/pdf', 4, "
                    "sha256('data'), 'clean')"
                ),
                {"i": files[name], "p": places[name], "k": f"files/{places[name]}/{files[name]}"},
            )
    ids = {"kept": id_of(kept), "gone": id_of(gone)}
    for id in ids.values():
        boss.do(id, "remove", reason=WHY, full_name="Amina Mfano")

    def clean_up(days: int) -> None:
        with owner.begin() as c:
            c.execute(
                text(
                    "UPDATE users SET removed_at = now() - make_interval(days => :d) WHERE id = :i"
                ),
                {"d": days, "i": ids["gone"]},
            )
        secret = {"x-schedule-secret": settings().schedule_secret.get_secret_value()}
        assert boss.client.post("/api/internal/daily", headers=secret).status_code == 200
        post.deliver()

    clean_up(29)
    assert boss.client.get(f"{PEOPLE}/{ids['gone']}").json()["status"] == "removed"
    clean_up(31)
    with owner.connect() as c:
        left = c.execute(text("SELECT title FROM projects WHERE title IN ('kept', 'gone')"))
        assert left.scalars().all() == ["kept"]
        row = c.execute(text("SELECT * FROM users WHERE id = :i"), {"i": ids["gone"]}).one()
        assert (row.status, row.email, row.full_name, row.password_hash) == ("closed",) + (
            None,
        ) * 3
        for table in ("sessions", "login_events", "blocked_devices", "admin_reasons", "jobs"):
            found = c.execute(
                text(f"SELECT count(*) FROM {table} WHERE user_id = :i"),  # noqa: S608
                {"i": ids["gone"]},
            )
            assert found.scalar_one() == 0, table
    assert store.stored() == {f"files/{places['kept']}/{files['kept']}"}
    assert boss.do(ids["gone"], "undo-remove").status_code == 404
    assert boss.do(ids["kept"], "undo-remove").json()["status"] == "active"
    again = {"full_name": "Amina", "email": "gone@example.com", "password": PASSWORD}
    kept.post("/api/v1/auth/sign-up", json=again)
    assert post.link("gone@example.com"), "The email address is free again"


HOLD = "UPDATE users SET status = 'banned', banned_at = now() WHERE id = :target"


def test_the_database_itself_refuses_what_the_app_should_never_ask(
    boss: Boss, owner: Engine, researcher: Researcher
) -> None:
    helper = Boss(researcher("db-helper@example.com"), owner)
    other = Boss(researcher("db-other@example.com"), owner)
    person = id_of(researcher("db-person@example.com"))
    for one in (helper, other):
        boss.do(one.id, "admin", admin=True)
    make_admin = "UPDATE users SET is_admin = true WHERE id = :target"
    remove = "UPDATE users SET status = 'removed', removed_at = now() WHERE id = :target"
    for who, target, sql in (
        (None, person, HOLD),
        (person, other.id, HOLD),
        (person, person, make_admin),
        (helper.id, person, make_admin),
        (helper.id, person, remove),
        (helper.id, other.id, HOLD),
        (helper.id, helper.id, HOLD),
        (boss.id, person, "UPDATE users SET status = 'closed' WHERE id = :target"),
    ):
        with engine().connect() as c:
            c.execute(text("SELECT set_config('app.user_id', :u, true)"), {"u": who or ""})
            with pytest.raises(ProgrammingError, match="permission denied"):
                c.execute(text(sql), {"target": target})
    with engine().connect() as c:
        c.execute(text("SELECT set_config('app.user_id', :u, true)"), {"u": helper.id})
        assert c.execute(text(HOLD), {"target": person}).rowcount == 1, "This one is allowed"


def test_the_deletion_role_can_only_blank(boss: Boss, researcher: Researcher) -> None:
    id = id_of(researcher("blank@example.com"))
    blank = "status = 'closed', password_hash = NULL, full_name = NULL, totp_secret_enc = NULL"
    private = create_engine(settings().privacy_url.get_secret_value())
    try:
        for change in (f"{blank}, email = NULL", "full_name = 'Someone Else'"):
            with private.connect() as c, pytest.raises(ProgrammingError, match="permission denied"):
                c.execute(text(f"UPDATE users SET {change} WHERE id = :i"), {"i": id})  # noqa: S608
        boss.do(id, "remove", reason=WHY, full_name="Amina Mfano")
        for change in (f"{blank}, email = 'thief@example.com'", "password_hash = 'x'"):
            with private.connect() as c, pytest.raises(ProgrammingError, match="permission denied"):
                c.execute(text(f"UPDATE users SET {change} WHERE id = :i"), {"i": id})  # noqa: S608
        with private.connect() as c:
            sql = f"UPDATE users SET {blank}, email = NULL WHERE id = :i"  # noqa: S608
            assert c.execute(text(sql), {"i": id}).rowcount == 1
    finally:
        private.dispose()
