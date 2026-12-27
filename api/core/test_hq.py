import pytest
from fastapi.testclient import TestClient
from pyotp.totp import TOTP
from sqlalchemy import Engine, text

from conftest import OWNER_URL, PASSWORD, Browser, Researcher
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

    assert mark_owner(OWNER_URL, email.upper()).startswith("Done")
    assert "already" in mark_owner(OWNER_URL, email)
    with pytest.raises(SystemExit, match="already has an owner"):
        mark_owner(OWNER_URL, "not-owner@example.com")

    assert boss.get(LOGINS).json()["type"] == "two_step_off"
    app, codes = turn_on(boss)
    assert boss.get("/api/v1/me").json()["hq_open"] is True
    first = boss.get(LOGINS, params={"limit": 1}).json()
    second = boss.get(LOGINS, params={"limit": 1, "cursor": first["next"]}).json()
    assert first["items"][0]["id"] != second["items"][0]["id"]

    turn_on(other)
    assert other.get(LOGINS).status_code == 404, "Two-step alone must not open HQ"

    again = browser()
    again.post("/api/v1/auth/sign-in", json={"email": email, "password": PASSWORD})
    assert again.get(LOGINS).json()["type"] == "code_needed"
    assert again.post(ENTER, json={"code": app.now()}).status_code == 401, "Code used already"
    assert again.post(ENTER, json={"code": codes[0]}).status_code == 204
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
