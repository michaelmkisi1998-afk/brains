from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from conftest import PASSWORD, Browser, Post, Researcher
from core.login_records import waiting_time

pytestmark = pytest.mark.database


def sign_in(client: TestClient, email: str, password: str = PASSWORD) -> int:
    body = {"email": email, "password": password}
    return client.post("/api/v1/auth/sign-in", json=body).status_code


def forget_waiting(owner: Engine, email: str) -> None:
    """Moves this person's wrong tries 16 minutes into the past."""
    with owner.begin() as c:
        c.execute(
            text(
                "UPDATE login_events SET created_at = created_at - interval '16 minutes' "
                "WHERE typed_email = :e"
            ),
            {"e": email},
        )


def test_a_person_can_join_sign_out_and_come_back(browser: Browser, post: Post) -> None:
    client = browser()
    email = "Joining@example.com"
    body = {"full_name": " Amina ", "email": email, "password": PASSWORD}
    assert client.post("/api/v1/auth/sign-up", json=body).status_code == 202
    assert client.get("/api/v1/me").status_code == 401

    before = client.post("/api/v1/auth/sign-in", json={"email": email, "password": PASSWORD})
    assert (before.status_code, before.json()["type"]) == (403, "email_not_confirmed")

    token = post.link(email.lower())
    wrong = {"token": token, "password": "not the password"}
    assert client.post("/api/v1/auth/confirm-email", json=wrong).status_code == 401
    right = {"token": token, "password": PASSWORD}
    assert client.post("/api/v1/auth/confirm-email", json=right).status_code == 200
    assert client.get("/api/v1/me").json()["full_name"] == "Amina"
    assert browser().post("/api/v1/auth/confirm-email", json=right).status_code == 410

    assert client.post("/api/v1/auth/sign-out").status_code == 204
    assert client.get("/api/v1/me").status_code == 401
    assert sign_in(client, email) == 200
    assert client.get("/api/v1/projects").json() == {"items": [], "next": None}


def test_a_new_password_ends_every_session(
    browser: Browser, post: Post, researcher: Researcher
) -> None:
    email = "reset@example.com"
    laptop = researcher(email)
    phone = browser()
    assert sign_in(phone, email) == 200
    client = browser()
    assert client.post("/api/v1/auth/password-reset", json={"email": email}).status_code == 202
    body = {"token": post.link(email), "password": "mvua-kubwa-dodoma"}
    weak = body | {"password": "password123"}
    assert client.post("/api/v1/auth/password-reset/finish", json=weak).status_code == 422
    assert client.post("/api/v1/auth/password-reset/finish", json=body).status_code == 200
    assert client.post("/api/v1/auth/password-reset/finish", json=body).status_code == 410
    assert laptop.get("/api/v1/me").status_code == 401
    assert phone.get("/api/v1/me").status_code == 401
    assert sign_in(client, email) == 401
    assert sign_in(client, email, "mvua-kubwa-dodoma") == 200


def test_sign_out_everywhere_ends_other_browsers(browser: Browser, researcher: Researcher) -> None:
    here, there = researcher("everywhere@example.com"), browser()
    assert sign_in(there, "everywhere@example.com") == 200
    assert here.post("/api/v1/auth/sign-out-everywhere").status_code == 204
    assert there.get("/api/v1/me").status_code == 401


def test_refresh_replaces_the_token(browser: Browser, researcher: Researcher) -> None:
    client = researcher("refresh@example.com")
    old = client.cookies["brains"]
    assert client.post("/api/v1/auth/refresh").status_code == 204
    assert client.get("/api/v1/me").status_code == 200
    thief = browser()
    thief.cookies.set("brains", old)
    assert thief.get("/api/v1/me").status_code == 401


def test_answers_never_reveal_whether_an_account_exists(
    browser: Browser, post: Post, researcher: Researcher
) -> None:
    known, unknown = "known@example.com", "unknown@example.com"
    researcher(known)
    client = browser()
    for path, extra in (
        ("sign-up", {"full_name": "X", "password": "mvua-kubwa-dodoma"}),
        ("password-reset", {}),
        ("confirm-email/resend", {}),
        ("sign-in", {"password": "not the password"}),
    ):
        answers: list[object] = []
        for email in (known, unknown if path != "sign-up" else "other@example.com"):
            got = client.post(f"/api/v1/auth/{path}", json={"email": email, **extra})
            answers.append((got.status_code, {**got.json(), "request_id": None}))
        assert answers[0] == answers[1], path
    post.deliver()
    assert sign_in(client, known) == 200, "Signing up again must not change the password"
    assert "You already have a BRAINS account" in [s for to, s, _ in post.sent if to == known]
    assert [s for to, s, _ in post.sent if to == unknown] == []


def test_a_stranger_cannot_prepare_an_account_for_someone_else(
    browser: Browser, post: Post
) -> None:
    """A stranger signs up with Amina's address. Amina's own password reset wins it back."""
    email = "amina-owns@example.com"
    stranger, amina = browser(), browser()
    body = {"full_name": "S", "email": email, "password": "the strangers one"}
    stranger.post("/api/v1/auth/sign-up", json=body)
    post.deliver()
    amina.post("/api/v1/auth/password-reset", json={"email": email})
    new = {"token": post.link(email), "password": PASSWORD}
    assert amina.post("/api/v1/auth/password-reset/finish", json=new).status_code == 200
    assert sign_in(stranger, email, "the strangers one") == 401
    assert sign_in(amina, email) == 200


def test_waiting_grows_then_locks() -> None:
    seconds = [waiting_time(n).total_seconds() for n in (0, 4, 5, 6, 9, 10, 50)]
    assert seconds == [0, 0, 5, 10, 80, 900, 900]


@pytest.mark.parametrize("exists", [True, False])
def test_wrong_passwords_slow_down_then_lock(
    browser: Browser, owner: Engine, researcher: Researcher, exists: bool
) -> None:
    email = f"locked-{exists}@example.com".lower()
    if exists:
        researcher(email)
    client = browser()
    assert [sign_in(client, email, "wrong password") for _ in range(6)] == [401] * 5 + [429]
    with owner.begin() as c:
        c.execute(
            text(
                "INSERT INTO login_events (id, typed_email, result) "
                "SELECT uuidv7(), :e, 'wrong_password' FROM generate_series(1, 5)"
            ),
            {"e": email},
        )
    locked = client.post("/api/v1/auth/sign-in", json={"email": email, "password": PASSWORD})
    assert locked.status_code == 429
    assert 800 < int(locked.headers["retry-after"]) <= 900
    forget_waiting(owner, email)
    assert sign_in(client, email) == (200 if exists else 401)


def test_many_guesses_at_once_do_not_get_past_the_limit(
    browser: Browser, owner: Engine, researcher: Researcher
) -> None:
    email = "burst@example.com"
    researcher(email)
    clients = [browser() for _ in range(20)]

    def guess(client: TestClient) -> int:
        return sign_in(client, email, "wrong password")

    with ThreadPoolExecutor(20) as pool:
        got = list(pool.map(guess, clients))
    assert set(got) <= {401, 429}
    assert got.count(401) <= 5


def test_every_try_is_recorded_without_the_password(
    browser: Browser, owner: Engine, researcher: Researcher, caplog: pytest.LogCaptureFixture
) -> None:
    email = "recorded@example.com"
    researcher(email)
    client = browser()
    sign_in(client, email, "secret-wrong-guess")
    sign_in(client, email)
    with owner.connect() as c:
        rows = c.execute(
            text(
                "SELECT result, address, user_agent FROM login_events WHERE typed_email = :e "
                "ORDER BY created_at, id"
            ),
            {"e": email},
        ).all()
        assert [r.result for r in rows] == ["signed_in", "wrong_password", "signed_in"]
        assert all(r.address and r.user_agent for r in rows)
        for table in ("login_events", "audit_events", "error_events", "jobs", "users"):
            everything = str(c.execute(text(f"SELECT t::text FROM {table} t")).all())  # noqa: S608
            assert "secret-wrong-guess" not in everything
            assert PASSWORD not in everything
    assert "secret-wrong-guess" not in caplog.text


def test_a_banned_person_learns_it_only_with_the_right_password(
    browser: Browser, post: Post, owner: Engine, researcher: Researcher
) -> None:
    email = "banned@example.com"
    client = researcher(email)
    with owner.begin() as c:
        c.execute(text("UPDATE users SET status = 'banned' WHERE email = :e"), {"e": email})
    assert client.get("/api/v1/me").status_code == 401
    assert sign_in(client, email, "wrong password") == 401
    assert sign_in(client, email) == 403
    sent = len(post.sent)
    client.post("/api/v1/auth/password-reset", json={"email": email})
    post.deliver()
    assert len(post.sent) == sent


def test_requests_from_other_websites_are_refused(researcher: Researcher) -> None:
    client = researcher("csrf@example.com")
    for origin in ("https://evil.example", "null", ""):
        got = client.post("/api/v1/auth/sign-out", headers={"origin": origin})
        assert got.status_code == 403
    del client.headers["origin"]
    assert client.post("/api/v1/auth/sign-out").status_code == 403
    assert client.get("/api/v1/me").status_code == 200


def test_what_was_typed_is_never_repeated_back(browser: Browser) -> None:
    body = {"email": "not an email", "password": "my-real-password", "extra": 1}
    got = browser().post("/api/v1/auth/sign-in", json=body)
    assert got.status_code == 422
    assert "my-real-password" not in got.text
    assert set(got.json()) == {"type", "title", "status", "detail", "action", "request_id"}


def test_only_five_links_an_hour(browser: Browser, post: Post, researcher: Researcher) -> None:
    email = "many-links@example.com"
    researcher(email)
    for _ in range(8):
        browser().post("/api/v1/auth/password-reset", json={"email": email})
        post.deliver()
    assert len([1 for to, _, _ in post.sent if to == email]) == 5


def test_old_links_and_old_sessions_stop_working(
    browser: Browser, post: Post, owner: Engine, researcher: Researcher
) -> None:
    email = "old@example.com"
    client = researcher(email)
    client.post("/api/v1/auth/password-reset", json={"email": email})
    token = post.link(email)
    with owner.begin() as c:
        past = {"t": timedelta(days=31)}
        c.execute(text("UPDATE one_time_tokens SET expires_at = expires_at - :t"), past)
        c.execute(text("UPDATE sessions SET expires_at = expires_at - :t"), past)
    body = {"token": token, "password": PASSWORD}
    assert client.post("/api/v1/auth/password-reset/finish", json=body).status_code == 410
    assert client.get("/api/v1/me").status_code == 401
