from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from pyotp.totp import TOTP
from sqlalchemy import Engine, text

from conftest import OWNER_URL, PASSWORD, Browser, Researcher
from core import accounts, two_step
from core.owner import mark_owner

pytestmark = pytest.mark.database
START, ON, ENTER = (f"/api/v1/auth/two-step/{x}" for x in ("start", "turn-on", "enter"))
LOGINS = "/api/v1/hq/logins"


def turn_on(client: TestClient) -> tuple[TOTP, list[str]]:
    secret = client.post(START, json={"password": PASSWORD}).json()["secret"]
    app = TOTP(secret)
    got = client.post(ON, json={"code": app.now()})
    assert got.status_code == 200
    return app, got.json()["codes"]


def test_owner_command_and_the_door_to_hq(
    browser: Browser, owner: Engine, researcher: Researcher
) -> None:
    email = "platform-owner@example.com"
    with pytest.raises(SystemExit, match="Sign up"):
        mark_owner(OWNER_URL, email)
    boss, other = researcher(email), researcher("not-owner@example.com")
    assert boss.get(LOGINS).status_code == 404

    with pytest.raises(SystemExit, match="two-step"):
        mark_owner(OWNER_URL, email)
    app, codes = turn_on(boss)
    assert boss.get(LOGINS).status_code == 404
    assert mark_owner(OWNER_URL, email.upper()).startswith("Done")
    assert "already" in mark_owner(OWNER_URL, email)
    with pytest.raises(SystemExit, match="already has an owner"):
        mark_owner(OWNER_URL, "not-owner@example.com")

    assert boss.get("/api/v1/me").json()["hq_open"] is True
    first = boss.get(LOGINS, params={"limit": 1}).json()
    second = boss.get(LOGINS, params={"limit": 1, "cursor": first["next"]}).json()
    assert first["items"][0]["id"] != second["items"][0]["id"]

    turn_on(other)
    assert other.get(LOGINS).status_code == 404, "Two-step alone must not open HQ"

    again = browser()
    again.post("/api/v1/auth/sign-in", json={"email": email, "password": PASSWORD})
    assert again.get(LOGINS).json()["type"] == "signed_out"
    # The very code that turned it on. On a slow computer, "now" may already have a new one.
    with owner.connect() as c:
        step = c.scalar(text("SELECT totp_last_step FROM users WHERE email = :e"), {"e": email})
    old = app.generate_otp(step)
    assert again.post(ENTER, json={"code": old}).status_code == 401, "Code used already"
    assert again.post(ENTER, json={"code": codes[0]}).status_code == 200
    assert again.get(LOGINS).status_code == 200
    assert again.post(ENTER, json={"code": codes[0]}).status_code == 401, "Works once"

    with owner.begin() as c:
        c.execute(text("UPDATE sessions SET two_step_at = two_step_at - interval '31 minutes'"))
    assert again.get(LOGINS).json()["type"] == "code_needed"


def test_two_step_needs_the_password_and_cannot_be_replaced(researcher: Researcher) -> None:
    client = researcher("two-step@example.com")
    assert client.post(START, json={"password": "wrong password"}).status_code == 401
    turn_on(client)
    assert client.post(START, json={"password": PASSWORD}).status_code == 409


def test_new_recovery_codes_need_the_phone_and_end_the_old_ones(
    browser: Browser, researcher: Researcher, owner: Engine
) -> None:
    email = "new-codes@example.com"
    client = researcher(email)
    fresh = "/api/v1/auth/two-step/new-codes"
    assert client.post(fresh, json={"code": "000000"}).json()["type"] == "two_step_off"
    phone, old = turn_on(client)
    assert client.post(fresh, json={"code": old[0]}).status_code == 401, "One must not give ten"
    with owner.begin() as c:  # A code works once, so the next would come in half a minute.
        c.execute(text("UPDATE users SET totp_last_step = NULL WHERE email = :e"), {"e": email})
    got = client.post(fresh, json={"code": phone.now()})
    new = got.json()["codes"]
    assert (got.status_code, len(new), set(new) & set(old)) == (200, 10, set())
    again = browser()
    again.post("/api/v1/auth/sign-in", json={"email": email, "password": PASSWORD})
    assert again.post(ENTER, json={"code": old[1]}).status_code == 401
    assert again.post(ENTER, json={"code": new[0]}).status_code == 200


def test_nobody_can_swap_the_phone_while_it_is_being_added(
    browser: Browser, researcher: Researcher, monkeypatch: pytest.MonkeyPatch
) -> None:
    email = "swap@example.com"
    person, thief = researcher(email), browser()
    thief.post("/api/v1/auth/sign-in", json={"email": email, "password": PASSWORD})
    secret = person.post(START, json={"password": PASSWORD}).json()["secret"]
    real = two_step.password_matches

    def slow(password: str, stored: str | None) -> bool:
        assert person.post(ON, json={"code": TOTP(secret).now()}).status_code == 200
        return real(password, stored)

    monkeypatch.setattr(two_step, "password_matches", slow)
    assert thief.post(START, json={"password": PASSWORD}).status_code == 409


def test_starting_two_step_cannot_be_used_to_guess_the_password(researcher: Researcher) -> None:
    client = researcher("guess-by-start@example.com")
    got = [client.post(START, json={"password": "wrong one"}).status_code for _ in range(6)]
    assert got == [401] * 5 + [429]


def test_turning_it_on_ends_sessions_that_gave_no_code(
    browser: Browser, researcher: Researcher
) -> None:
    email = "older-session@example.com"
    person, older = researcher(email), browser()
    older.post("/api/v1/auth/sign-in", json={"email": email, "password": PASSWORD})
    _, codes = turn_on(person)
    assert older.post(ENTER, json={"code": codes[0]}).status_code == 401
    assert person.get("/api/v1/me").status_code == 200


def test_a_sign_in_while_two_step_is_turned_on_still_needs_the_code(
    browser: Browser, researcher: Researcher, monkeypatch: pytest.MonkeyPatch
) -> None:
    email = "overlap@example.com"
    person = researcher(email)
    secret = person.post(START, json={"password": PASSWORD}).json()["secret"]
    real = accounts.password_matches

    def slow(password: str, stored: str | None) -> bool:
        assert person.post(ON, json={"code": TOTP(secret).now()}).status_code == 200
        return real(password, stored)

    monkeypatch.setattr(accounts, "password_matches", slow)
    got = browser().post("/api/v1/auth/sign-in", json={"email": email, "password": PASSWORD})
    assert (got.status_code, got.json()) == (200, {"me": None})


def test_codes_guessed_from_many_places_stop(
    browser: Browser, owner: Engine, researcher: Researcher
) -> None:
    email = "many-code-places@example.com"
    _, codes = turn_on(researcher(email))
    with owner.begin() as c:
        c.execute(
            text(
                "INSERT INTO login_events (id, user_id, typed_email, result, address) "
                "SELECT uuidv7(), id, email, 'wrong_code', '198.51.100.' || n "
                "FROM users, generate_series(1, 50) n WHERE email = :e"
            ),
            {"e": email},
        )
    body = {"email": email, "password": PASSWORD}
    for address, answer in (("192.0.2.50", 429), ("testclient", 200)):
        client = browser(address)
        client.post("/api/v1/auth/sign-in", json=body)
        assert client.post(ENTER, json={"code": codes[0]}).status_code == answer, address


def test_a_stolen_password_is_not_enough(
    browser: Browser, owner: Engine, researcher: Researcher
) -> None:
    email = "stolen@example.com"
    first, elsewhere = researcher(email), browser()
    body = {"email": email, "password": PASSWORD}
    elsewhere.post("/api/v1/auth/sign-in", json=body)
    _, codes = turn_on(first)
    assert elsewhere.get("/api/v1/me").status_code == 401, "Sessions without a code end"

    thief = browser()
    got = thief.post("/api/v1/auth/sign-in", json=body)
    assert (got.status_code, got.json()) == (200, {"me": None})
    halfway = thief.cookies["brains"]
    for method, path in (
        ("GET", "/api/v1/me"),
        ("GET", "/api/v1/projects"),
        ("POST", "/api/v1/auth/refresh"),
        ("POST", "/api/v1/auth/sign-out-everywhere"),
        ("POST", START),
    ):
        assert thief.request(method, path, json={"password": PASSWORD}).status_code == 401, path
    with owner.connect() as c:
        query = text("SELECT expires_at - created_at < interval '11 minutes' FROM sessions s ")
        newest = text(query.text + "ORDER BY created_at DESC LIMIT 1")
        assert c.execute(newest).scalar_one(), "Waiting for a code must not last"

    assert thief.post(ENTER, json={"code": "000000"}).status_code == 401
    assert thief.get("/api/v1/me").status_code == 401
    done = thief.post(ENTER, json={"code": codes[0]})
    assert (done.status_code, done.json()["email"]) == (200, email)
    assert thief.cookies["brains"] != halfway, "The token must change once signed in"
    assert thief.get("/api/v1/me").status_code == 200
    with owner.connect() as c:
        query = text(
            "SELECT result FROM login_events WHERE typed_email = :e ORDER BY created_at, id"
        )
        results = [r.result for r in c.execute(query, {"e": email})]
    assert results[-4:] == ["right_password", "wrong_code", "right_code", "signed_in"]


def test_an_admin_without_two_step_cannot_open_hq(owner: Engine, researcher: Researcher) -> None:
    client = researcher("bare-admin@example.com")
    with owner.begin() as c:
        c.execute(text("UPDATE users SET is_admin = true WHERE email = 'bare-admin@example.com'"))
    assert client.get(LOGINS).json()["type"] == "two_step_off"


def test_a_thief_with_the_password_cannot_block_the_code(
    browser: Browser, researcher: Researcher
) -> None:
    email = "blocked-code@example.com"
    _, codes = turn_on(researcher(email))
    body = {"email": email, "password": PASSWORD}
    thief, person = browser("203.0.113.7"), browser("192.0.2.7")
    for client in (thief, person):
        client.post("/api/v1/auth/sign-in", json=body)
    tries = [thief.post(ENTER, json={"code": "000000"}).status_code for _ in range(6)]
    assert tries == [401] * 5 + [429]
    assert person.post(ENTER, json={"code": codes[0]}).status_code == 200


@pytest.mark.parametrize("kind", ["phone", "recovery"])
def test_one_code_sent_twice_at_once_works_once(
    browser: Browser, owner: Engine, researcher: Researcher, kind: str
) -> None:
    email = f"same-{kind}-code@example.com"
    app, codes = turn_on(researcher(email))
    clients = [browser(f"192.0.2.{n}") for n in range(8)]
    for client in clients:
        client.post("/api/v1/auth/sign-in", json={"email": email, "password": PASSWORD})
    with owner.begin() as c:
        # At places not seen before, the account's own limit would answer first.
        c.execute(
            text(
                "INSERT INTO login_events (id, user_id, typed_email, result, address) "
                "SELECT uuidv7(), id, email, 'signed_in', '192.0.2.' || n "
                "FROM users, generate_series(0, 7) n WHERE email = :e"
            ),
            {"e": email},
        )
    # Turning it on used the present code, so this is the next one.
    code = codes[0] if kind == "recovery" else app.at(datetime.now(UTC) + timedelta(seconds=30))

    def send(client: TestClient) -> int:
        return client.post(ENTER, json={"code": code}).status_code

    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(send, clients))
    assert sorted(got) == [200] + [401] * 7


def test_codes_cannot_be_guessed(researcher: Researcher) -> None:
    client = researcher("guess@example.com")
    turn_on(client)
    got = [client.post(ENTER, json={"code": "000000"}).status_code for _ in range(6)]
    assert got == [401] * 5 + [429]


def test_the_secret_is_encrypted(owner: Engine, researcher: Researcher) -> None:
    client = researcher("encrypted@example.com")
    secret = client.post(START, json={"password": PASSWORD}).json()["secret"]
    with owner.connect() as c:
        query = text("SELECT totp_secret_enc FROM users WHERE email = 'encrypted@example.com'")
        stored = c.execute(query).scalar_one()
    assert secret.encode() not in bytes(stored)
