"""A small study with two sections, and Claude's answers about it, for tests across modules."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from sqlalchemy import Engine, text

from ai.stub_for_tests import Answer, Claude, stand_in
from conftest import Post, Researcher
from core.test_files import project
from modules.audit.schemas import Solution, WeakPoint, WeakPoints
from modules.audit.tasks import AREAS
from modules.research.schemas import FoundLink, FoundPart, FoundParts, FoundSection

PROBLEM = "Most wells in Dodoma are dry."
AIM = "To find out why wells run dry."
ASKS = "Why do wells run dry?"
NOTHING = WeakPoints(weak_points=[])


@pytest.fixture
def claude(owner: Engine, monkeypatch: pytest.MonkeyPatch) -> Iterator[Claude]:
    yield stand_in(monkeypatch)
    with owner.begin() as c:
        c.execute(text("DELETE FROM app_settings WHERE name = 'ai'"))


@dataclass
class Study:
    client: TestClient
    post: Post
    claude: Claude
    at: str
    document: str
    problem: str
    aims: str

    def section(self, id: str) -> dict[str, Any]:
        return self.client.get(f"{self.document}/sections/{id}").json()

    def words(self, id: str) -> list[str]:
        blocks = self.section(id)["blocks"]
        return ["".join(r["text"] for r in b["runs"]) for b in blocks]

    def write(self, id: str, *lines: str) -> None:
        now = self.section(id)
        blocks = [{"kind": "paragraph", "runs": [{"text": line}]} for line in lines]
        body = {"heading": now["heading"], "level": 1, "blocks": blocks}
        match = {"If-Match": str(now["row_version"])}
        done = self.client.put(f"{self.document}/sections/{id}", json=body, headers=match)
        assert done.status_code == 200, done.text

    def found(self) -> FoundParts:
        return FoundParts(
            parts=[
                part("P1", "problem_statement", PROBLEM, self.problem),
                part("O1", "objective", AIM, self.aims, scope="general"),
                part("O2", "objective", "To count dry wells.", self.aims, scope="specific"),
                part("Q1", "question", ASKS, self.aims),
                part("X1", "ethics", "Ethics was approved.", self.aims, quote="not in the text"),
            ],
            links=[
                FoundLink(from_key="Q1", to_key="O2", relation="answers"),
                FoundLink(from_key="O2", to_key="P1", relation="addresses"),
            ],
            sections=[FoundSection(section_id=self.problem, keys=["O2"])],
        )

    def check(self, *found: WeakPoint) -> dict[str, Any]:
        """The first area finds these, and the others find nothing."""
        areas = len(AREAS) - 1
        twice: list[Answer] = [self.found()] * 2  # X1 is asked about once more, then left out.
        self.claude.answers = [*twice, WeakPoints(weak_points=list(found))]
        self.claude.answers += [NOTHING] * (areas - 1)
        assert self.client.post(f"{self.document}/recon").status_code == 202
        self.post.deliver()
        return self.recon()

    def recon(self) -> dict[str, Any]:
        return self.client.get(f"{self.document}/recon").json()

    def solution(self, issue: dict[str, Any], *answers: Answer) -> dict[str, Any]:
        self.claude.answers = list(answers)
        made = self.client.post(f"{self.at}/issues/{issue['id']}/solution")
        assert made.status_code == 202, made.text
        self.post.deliver()
        return self.client.get(f"{self.at}/solutions/{made.json()['id']}").json()

    def decide(self, id: str, how: str, **body: object) -> Response:
        return self.client.post(f"{self.at}/solutions/{id}/{how}", json=body)

    def map(self) -> dict[str, Any]:
        return self.client.get(f"{self.at}/research").json()

    def part(self, content: str) -> dict[str, Any]:
        return next(p for p in self.map()["components"] if p["content"] == content)


def part(key: str, kind: str, content: str, section: str, **other: Any) -> FoundPart:
    empty = dict.fromkeys(("scope", "name", "role", "measurement", "definition"))
    base = {"key": key, "kind": kind, "content": content, "section_id": section, "quote": content}
    return FoundPart.model_validate(empty | base | other)


def weak(section: str | None, **other: Any) -> WeakPoint:
    base = {
        "category": "problem",
        "severity": "major",
        "certainty": "definite",
        "title": "The size of the problem is missing",
        "explanation": "It says most wells, with no number and no source.",
        "why_it_matters": "An examiner asks for evidence.",
        "recommendation": "Say how many wells, and cite the source.",
        "section_id": section,
        "paragraph": 2,
        "quote": "wells in Dodoma are dry",
        "component_ids": [],
    }
    return WeakPoint.model_validate(base | other)


def fix(section: str, new: str, *, parts: list[dict[str, str]] | None = None) -> Solution:
    return Solution.model_validate(
        {
            "solution": "Say that the size is not known yet.",
            "rationale": "It is true and needs no invented number.",
            "remaining_weakness": None,
            "alternatives": ["Cite the district report."],
            "sections": [
                {
                    "section_id": section,
                    "edits": [{"paragraph": 1, "action": "replace", "text": new}],
                }
            ],
            "parts": parts or [],
        }
    )


@pytest.fixture
def study(researcher: Researcher, post: Post, claude: Claude) -> Study:
    client = researcher(f"recon-{uuid4().hex[:8]}@example.com")
    at = project(client).removesuffix("/files")
    made = client.post(f"{at}/documents", json={"kind": "proposal", "title": "Wells"})
    document = f"{at}/documents/{made.json()['id']}"
    ids: list[str] = []
    for heading in ("The problem", "Objectives"):
        new = {"heading": heading, "level": 1, "after": ids[-1] if ids else None}
        ids.append(client.post(f"{document}/sections", json=new).json()["id"])
    out = Study(client, post, claude, at, document, *ids)
    out.write(ids[0], PROBLEM)
    out.write(ids[1], AIM, "To count dry wells.", ASKS)
    return out
