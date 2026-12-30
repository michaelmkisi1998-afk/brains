"""The analysis plan and the sample size, on a real database."""

from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from conftest import Researcher
from core.database import engine
from core.test_files import project
from core.test_separation import act

pytestmark = pytest.mark.database
WHY = "It compares two groupings of the same people."


@dataclass
class Desk:
    client: TestClient
    at: str
    aim: str = ""
    dry: str = ""
    depth: str = ""
    village: str = ""

    def part(self, kind: str, content: str, **details: Any) -> str:
        body = {"kind": kind, "content": content, "details": details}
        made = self.client.post(f"{self.at}/research", json=body)
        assert made.status_code == 201, made.text
        return made.json()["id"]

    def plan(self) -> dict[str, Any]:
        made = self.client.post(f"{self.at}/analysis-plans")
        assert made.status_code == 201, made.text
        return made.json()

    def step(self, plan: str, **other: Any) -> Response:
        body = {
            "objective_id": self.aim,
            "method": "chi_square",
            "backup_method": "fisher_exact",
            "rationale": WHY,
            "variables": [
                {"variable_id": self.dry, "role": "outcome"},
                {"variable_id": self.village, "role": "exposure"},
            ],
        }
        return self.client.post(f"{self.at}/analysis-plans/{plan}/steps", json=body | other)

    def write(self, plan: dict[str, Any], **other: Any) -> dict[str, Any]:
        body = {"primary_outcome_id": self.dry, "missing_data_approach": "Leave them out."} | other
        match = {"If-Match": str(plan["row_version"])}
        at = f"{self.at}/analysis-plans/{plan['id']}"
        done = self.client.put(at, json=body, headers=match)
        assert done.status_code == 200, done.text
        return done.json()

    def lock(
        self, plan: dict[str, Any], *, seen: bool = False, reason: str | None = None
    ) -> Response:
        body = {"data_already_seen": seen, "reason": reason}
        match = {"If-Match": str(plan["row_version"])}
        return self.client.post(
            f"{self.at}/analysis-plans/{plan['id']}/lock", json=body, headers=match
        )

    def locked(self) -> dict[str, Any]:
        plan = self.plan()
        assert self.step(plan["id"]).status_code == 201
        done = self.lock(self.write(plan))
        assert done.status_code == 200, done.text
        return done.json()


def filled(client: TestClient, at: str) -> Desk:
    out = Desk(client, at)
    out.aim = out.part("objective", "To compare dry wells between villages.", scope="specific")
    out.dry = out.part("variable", "Dry or not", name="dry", measurement="nominal")
    out.village = out.part("variable", "Village", name="village", measurement="nominal")
    out.depth = out.part("variable", "Depth in metres", name="depth", measurement="ratio")
    return out


@pytest.fixture
def desk(researcher: Researcher) -> Desk:
    client = researcher(f"plan-{uuid4().hex[:8]}@example.com")
    return filled(client, project(client).removesuffix("/files"))


def test_a_plan_locks_only_when_nothing_is_missing(desk: Desk) -> None:
    plan = desk.plan()
    assert any("No analysis answers" in p for p in plan["problems"])
    assert desk.lock(plan).json()["type"] == "plan_not_ready"
    bad = {"method": "t_test", "backup_method": None, "groups": 2}
    [step] = desk.step(plan["id"], **bad).json()["steps"]
    assert any("needs a number" in p for p in step["problems"])
    at = f"{desk.at}/analysis-plans/{plan['id']}/steps/{step['id']}"
    assert desk.client.delete(at).json()["steps"] == []
    shown = desk.step(plan["id"]).json()
    assert shown["steps"][0]["problems"] == []
    assert shown["problems"] == [
        "Choose the main outcome.",
        "Say what you will do about missing answers.",
    ]
    done = desk.lock(desk.write(shown)).json()
    assert (done["status"], len(done["checksum"]), done["made_after_data"]) == ("locked", 64, False)


def test_a_locked_plan_refuses_every_change(desk: Desk) -> None:
    plan = desk.locked()
    assert desk.step(plan["id"]).json()["type"] == "plan_locked"
    at = f"{desk.at}/analysis-plans/{plan['id']}"
    match = {"If-Match": str(plan["row_version"])}
    assert desk.client.put(at, json={}, headers=match).status_code == 409
    assert desk.client.delete(f"{at}/steps/{plan['steps'][0]['id']}").status_code == 409
    where = UUID(desk.at.rsplit("/", 1)[1])
    for sql in (
        "UPDATE analysis_plans SET significance_level = 0.1",
        "UPDATE analysis_plans SET status = 'draft', locked_at = NULL",
        "UPDATE analysis_plan_steps SET method = 't_test'",
        "DELETE FROM analysis_plan_steps",
        "DELETE FROM plan_step_variables",
        "UPDATE plan_step_variables SET role = 'group'",
    ):
        with engine().connect() as c:
            act(c, None, where)
            with pytest.raises(DBAPIError, match="cannot change"):
                c.execute(text(sql))
    with engine().connect() as c:
        act(c, None, where)
        other = "SELECT count(*) FROM plan_step_variables v JOIN analysis_plan_steps s "
        same = c.execute(text(other + "ON s.id = v.step_id AND s.plan_id <> v.plan_id"))
        assert same.scalar_one() == 0, "A variable must name the plan of its step"


def test_a_change_needs_a_reason_and_is_written_down(desk: Desk) -> None:
    first = desk.locked()
    draft = desk.plan()
    assert (draft["number"], len(draft["steps"])) == (2, 1), "It starts as a copy"
    assert desk.client.post(f"{desk.at}/analysis-plans").json()["type"] == "draft_waiting"
    assert desk.lock(draft).json()["type"] == "needs_reason"
    why = "The depth of each well can be measured too."
    assert desk.lock(draft, reason=why).json()["type"] == "nothing_changed"

    deep = [
        {"variable_id": desk.depth, "role": "outcome"},
        {"variable_id": desk.village, "role": "group"},
    ]
    added = desk.step(
        draft["id"], method="t_test", backup_method="mann_whitney", groups=2, variables=deep
    ).json()
    done = desk.lock(added, seen=True, reason=why).json()
    assert [s["is_exploratory"] for s in done["steps"]] == [False, True]

    listed = desk.client.get(f"{desk.at}/analysis-plans").json()
    assert [(p["number"], p["replaced"]) for p in listed["plans"]] == [(2, False), (1, True)]
    [change] = listed["changes"]
    assert (change["reason"], change["data_already_seen"]) == (why, True)
    assert change["changes"] == [
        'Added: Independent t-test of depth, village, for "To compare dry wells between villages.".'
    ]
    assert listed["data_seen"] is True
    old = desk.client.get(f"{desk.at}/analysis-plans/{first['id']}").json()
    assert (old["checksum"], len(old["steps"])) == (first["checksum"], 1), "The old one stands"

    third = desk.plan()
    step = {"method": "cross_table", "backup_method": None}
    third = desk.step(third["id"], **step).json()
    last = desk.lock(third, seen=False, reason=why).json()
    assert [s["is_exploratory"] for s in last["steps"]] == [False, True, True], (
        "Nobody can take back that the data were seen"
    )


def test_a_plan_after_the_data_says_so(desk: Desk) -> None:
    plan = desk.plan()
    desk.step(plan["id"])
    assert desk.lock(desk.write(plan), seen=True).json()["made_after_data"] is True


def test_a_changed_objective_marks_the_locked_plan(desk: Desk) -> None:
    plan = desk.locked()
    assert plan["out_of_date"] == []
    body = {"content": "To compare dry wells between districts."}
    at = f"{desk.at}/research/{desk.aim}"
    assert desk.client.put(at, json=body, headers={"If-Match": "1"}).status_code == 200
    shown = desk.client.get(f"{desk.at}/analysis-plans/{plan['id']}").json()
    assert shown["out_of_date"] == [desk.aim]


def test_a_late_save_does_not_replace_a_newer_one(desk: Desk) -> None:
    plan = desk.plan()
    desk.write(plan)
    assert desk.lock(plan).status_code == 412


def test_advice_from_the_variables(desk: Desk) -> None:
    def ask(groups: int | None, *parts: tuple[str, str]) -> dict[str, Any]:
        body = {"groups": groups}
        body |= {"variables": [{"variable_id": i, "role": r} for i, r in parts]}  # pyright: ignore[reportArgumentType]
        return desk.client.post(f"{desk.at}/analysis-methods/suggest", json=body).json()

    found = ask(2, (desk.depth, "outcome"), (desk.village, "group"))
    assert (found["method"], found["backup_method"]) == ("t_test", "mann_whitney")
    assert ask(None, (desk.depth, "outcome"), (desk.village, "group"))["method"] is None
    assert len(desk.client.get(f"{desk.at}/analysis-methods").json()) >= 20


def test_nobody_else_sees_or_uses_it(desk: Desk, researcher: Researcher) -> None:
    plan = desk.locked()
    stranger = researcher(f"stranger-{uuid4().hex[:8]}@example.com")
    assert stranger.get(f"{desk.at}/analysis-plans").status_code == 404
    own = project(stranger).removesuffix("/files")
    assert stranger.get(f"{own}/analysis-plans/{plan['id']}").status_code == 404
    mine = stranger.post(f"{own}/analysis-plans").json()
    body = {"objective_id": desk.aim, "method": "frequencies", "rationale": WHY}
    steps = f"{own}/analysis-plans/{mine['id']}/steps"
    assert stranger.post(steps, json=body).status_code == 404


def test_a_sample_size_is_kept_with_its_reasons(desk: Desk) -> None:
    ask = {"method": "one_proportion", "expected": 0.5, "margin": 0.05, "non_response": 0.1}
    shown = desk.client.post(f"{desk.at}/sample-size/calculate", json={"ask": ask}).json()
    # 1.95996^2 x 0.25 / 0.0025 = 384.146, and divided by 0.9 that is 426.83.
    assert shown["total"] == 427
    body = {"ask": ask, "source": "No earlier study was found, so 50% gives the largest sample."}
    body |= {"reasons": {"margin of error": "Usual in household surveys."}}
    headers = {"Idempotency-Key": "a"}
    for _ in range(2):
        kept = desk.client.post(f"{desk.at}/sample-size", json=body, headers=headers)
        assert kept.status_code == 201, kept.text
    [one] = desk.client.get(f"{desk.at}/sample-size").json()["items"]
    inputs = {i["name"]: i for i in one["calculation"]["inputs"]}
    assert inputs["expected proportion"]["source"] == body["source"]
    assert inputs["margin of error"]["reason"] == "Usual in household surveys."
    bad = desk.client.post(f"{desk.at}/sample-size/calculate", json={"ask": ask | {"margin": 0.6}})
    assert (bad.status_code, bad.json()["type"]) == (422, "impossible_input")
