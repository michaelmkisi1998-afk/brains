"""A study with forms, operators and phones, for the tests of field work. Everybody is invented."""

import json
from collections.abc import Iterator
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import timedelta
from hashlib import sha256
from typing import Any
from uuid import UUID, uuid4

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from sqlalchemy import Engine, text

from conftest import Post, Researcher
from core import files
from core.test_files import project
from main import app
from modules.fieldwork import joining

Json = dict[str, Any]
SYNC = "/api/v1/sync"
SECRET = "a-secret-that-the-phone-made-and-saved-before-1"  # noqa: S105
JPEG = b"\xff\xd8\xff\xe0 an invented photo"
SOUND = b"\0\0\0\x18ftypM4A  an invented voice"


def ask(key: str, type: str, **other: Any) -> Json:
    return {"key": key, "type": type, "label": {"en": f"The {key}"}} | other


HOUSE: Json = {
    "requires_consent": True,
    "consent_text": {"en": "May I ask you?"},
    "sections": [
        {
            "title": {"en": "Home"},
            "questions": [
                ask("village", "short_text", required=True),
                ask("head", "short_text", identifier=True),
                ask("picture", "image"),
                ask("voice", "audio", identifier=True),
                ask(
                    "people",
                    "repeat_group",
                    questions=[
                        ask("called", "short_text", identifier=True),
                        ask("age", "integer", constraints={"min": 0, "max": 120}),
                    ],
                ),
            ],
        }
    ],
}
PATIENTS: Json = {
    "sections": [
        {
            "title": {"en": "File"},
            "questions": [
                ask("study_number", "short_text", required=True),
                ask("weight", "decimal"),
            ],
        }
    ]
}


def sha(data: bytes) -> str:
    return sha256(data).hexdigest()


@dataclass
class Handset:
    """A phone. It keeps what it made, as the real one does, so that it can send it again."""

    client: TestClient
    forms: dict[str, str]
    """By title, the ID of the version."""

    def record(self, answers: Json, form: str = "House", **other: Any) -> Json:
        base: Json = {"id": str(uuid4()), "form": self.forms[form], "answers": answers}
        base |= {"consent": True if form == "House" else None, "app_version": "1.0.0"}
        base |= {"started_at": "2026-12-30T08:00:00+03:00"}
        base |= {"completed_at": "2026-12-30T08:20:00+03:00"}
        return self.wrap(json.dumps(base | other), id=(base | other)["id"])

    def wrap(self, words: str, id: str) -> Json:
        return {"id": id, "sha256": sha(words.encode()), "text": words}

    def post(self, *records: Any) -> Response:
        return self.client.post(f"{SYNC}/records", json={"records": list(records)})

    def send(self, *records: Any) -> list[Json]:
        done = self.post(*records)
        assert done.status_code == 200, done.text
        return done.json()["results"]

    def standing(self, record: Json) -> Json:
        name = {k: record[k] for k in ("id", "sha256")}
        done = self.client.post(f"{SYNC}/records/standing", json={"records": [name]})
        assert done.status_code == 200, done.text
        return done.json()["results"][0]

    def name(self, record: Json, key: str, data: bytes) -> Json:
        base = {"record_id": record["id"], "record_sha256": record["sha256"]}
        return base | {"question_key": key, "sha256": sha(data)}

    def ask(
        self, record: Json, key: str, data: bytes, type: str = "jpeg", **other: Any
    ) -> Response:
        body = self.name(record, key, data) | {"type": type, "bytes": len(data)} | other
        return self.client.post(f"{SYNC}/media", json=body)

    def confirm(self, record: Json, key: str, data: bytes) -> Response:
        return self.client.post(f"{SYNC}/media/confirm", json=self.name(record, key, data))

    def me(self) -> Response:
        return self.client.get(f"{SYNC}/me")


def upload(answer: Response, data: bytes) -> None:
    assert answer.status_code == 200, answer.text
    assert httpx.put(answer.json()["upload"]["url"], content=data).status_code == 200


@dataclass
class Camp:
    client: TestClient
    at: str
    owner: Engine
    post: Post
    titles: dict[str, str] = field(default_factory=dict[str, str])
    """By title, the ID of the form."""

    @property
    def project(self) -> UUID:
        return UUID(self.at.split("/")[-1])

    def do(self, way: str, body: Json | None = None, method: str = "POST") -> Json:
        done = self.client.request(method, f"{self.at}/{way}", json=body)
        assert done.status_code in (200, 201), done.text
        return done.json()

    def get(self, way: str) -> Json:
        return self.do(way, method="GET")

    def publish(self, title: str, definition: Json, kind: str = "questionnaire") -> int:
        """A new form, or a new version of the one with this title. Returns its number."""
        if title in self.titles:
            made = self.do(f"instruments/{self.titles[title]}/draft")
        else:
            made = self.do("instruments", {"kind": kind, "title": title})
            self.titles[title] = made["id"]
        at = f"{self.at}/instruments/{made['id']}"
        for way, method in (("draft", "PUT"), ("versions/{}/publish", "POST")):
            match = {"If-Match": str(made["draft"]["row_version"])}
            number = made["draft"]["number"]
            body = {"title": title, "definition": definition} if method == "PUT" else None
            done = self.client.request(
                method, f"{at}/{way.format(number)}", json=body, headers=match
            )
            assert done.status_code == 200, done.text
            made = done.json() if method == "PUT" else made
        return made["draft"]["number"]

    def operator(self, name: str = "Juma", *forms: str) -> str:
        id = self.do("operators", {"name": name})["id"]
        for title in forms or self.titles:
            self.give(id, title)
        return id

    def give(self, id: str, title: str, number: int = 1, **other: Any) -> Json:
        body = {"instrument_id": self.titles[title], "number": number} | other
        return self.do(f"operators/{id}/forms", body)

    def code(self, id: str) -> str:
        return self.do(f"operators/{id}/code")["code"]

    def phone(self, id: str) -> Handset:
        joined = join(self.code(id), secret=uuid4().hex * 2)
        assert joined.status_code == 200, joined.text
        return handset(joined.json()["token"])

    def run(self, sql: str, **values: Any) -> list[Any]:
        """As the owner of the database, to look at everything or to move the clock."""
        with self.owner.begin() as c:
            done = c.execute(text(sql), {"p": self.project} | values if ":p" in sql else values)
            return list(done.all()) if done.returns_rows else []

    def user_of(self, operator: str) -> str:
        [(user,)] = self.run("SELECT user_id FROM enumerators WHERE id = :i", i=operator)
        return str(user)

    def days_ago(self, table: str, id: str, days: float) -> None:
        change = f"UPDATE {table} SET revoked_at = now() - :d WHERE id = :i"  # noqa: S608
        self.run(change, d=timedelta(days=days), i=id)

    def count(self, table: str) -> int:
        return self.run(f"SELECT count(*) FROM {table} WHERE project_id = :p")[0][0]  # noqa: S608


def join(code: str, secret: str = SECRET, **other: Any) -> Response:
    body = {"code": code, "phone_secret": secret, "platform": "android"} | other
    return TestClient(app).post(f"{SYNC}/join", json=body)


def handset(token: str) -> Handset:
    client = TestClient(app, headers={"authorization": f"Bearer {token}"})
    found = client.get(f"{SYNC}/me")
    forms = {f["title"]: f["id"] for f in found.json().get("forms", ())}
    return Handset(client, forms)


@pytest.fixture
def tries(monkeypatch: pytest.MonkeyPatch) -> dict[str, int]:
    """Not in Redis, where one run of the tests would count for the next."""
    counts: dict[str, int] = {}

    def count(name: str, seconds: int, amount: int = 1) -> int:
        counts[name] = counts.get(name, 0) + amount
        return counts[name]

    monkeypatch.setattr(joining, "count", count)
    monkeypatch.setattr(files, "count", count)
    return counts


@pytest.fixture
def camp(
    owner: Engine, researcher: Researcher, post: Post, tries: dict[str, int]
) -> Iterator[Camp]:
    client = researcher(f"amina-{uuid4().hex[:8]}@example.com")
    made = Camp(client, project(client).removesuffix("/files"), owner, post)
    made.publish("House", HOUSE)
    made.publish("Patients", PATIENTS, "record_extraction")
    yield made
    with suppress(Exception):
        made.run("DELETE FROM app_settings WHERE name = 'maintenance'")
