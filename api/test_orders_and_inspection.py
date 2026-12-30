"""Practice marks and the supervisor's comments, with a real database and a stand-in for Claude."""

from typing import Any
from uuid import uuid4

import pytest

import study_for_tests
from conftest import Boss, Researcher
from finishing_for_tests import while_it_finishes
from modules.audit.schemas import WeakPoint
from modules.feedback.schemas import SolutionWithReply
from modules.mock_exam.schemas import LostMark, Marking, PartThere
from study_for_tests import PROBLEM, Study, fix, weak

pytestmark = [pytest.mark.database, pytest.mark.usefixtures("bucket")]
claude, study = study_for_tests.claude, study_for_tests.study

SHEET = {
    "Title, abstract, front pages": 5,
    "Introduction": 11,
    "Literature review": 10,
    "Methodology": 19,
    "Results and discussion": 30,
    "Conclusions and recommendations": 11,
    "References and appendices": 6,
    "Writing style": 3,
    "Originality": 5,
}
LATER = {"Results and discussion", "Conclusions and recommendations"}


def lost(part: str, marks: float, issue: str | None, new: WeakPoint | None = None) -> LostMark:
    reason = f"The {part.lower()} has a fault here."
    return LostMark(part=part, marks=marks, reason=reason, issue_id=issue, weak_point=new)


def marking(*some: LostMark) -> Marking:
    return Marking(parts=[PartThere(part=p, there=p not in LATER) for p in SHEET], lost=list(some))


def inspect(study: Study, *answers: Marking) -> dict[str, Any]:
    study.claude.answers = list(answers)
    assert study.client.post(f"{study.document}/inspection").status_code == 202
    assert study.client.get(f"{study.document}/inspection").json()["being_marked"] is True
    study.post.deliver()
    return study.client.get(f"{study.document}/inspection").json()


def test_only_the_parts_that_exist_are_marked(study: Study) -> None:
    refused = study.client.post(f"{study.document}/inspection")
    assert (refused.status_code, refused.json()["type"]) == (409, "recon_first")
    [issue] = study.check(weak(study.problem))["issues"]
    gap = weak(None, title="There is no literature review", quote=None, paragraph=None)
    seen = inspect(
        study,
        marking(
            lost("Introduction", 3.5, issue["id"]),
            lost("Literature review", 10, None, gap),
        ),
    )
    score = seen["score"]
    assert score["label"] == "Practice score, not a university mark"
    # 59 marks can be earned without results and conclusions, and 13.5 were lost.
    assert (score["available"], score["awarded"], score["score"]) == (59, 45.5, 77.12)
    assert set(score["not_counted"]) == LATER
    first, second = score["fix_first"]
    assert (first["marks"], first["place"]) == (10, "Missing from the document")
    assert (second["marks"], second["place"], second["issue_id"]) == (
        3.5,
        "The problem",
        issue["id"],
    )
    titles = {i["id"]: i["title"] for i in study.recon()["issues"]}
    assert titles[first["issue_id"]] == gap.title, "It can be opened and fixed in Recon"
    study.client.post(f"{study.at}/issues/{first['issue_id']}/resolve")
    again = study.client.get(f"{study.document}/inspection").json()["score"]
    assert [x["marks"] for x in again["fix_first"]] == [3.5]


def test_a_mark_is_never_lost_without_a_good_reason(study: Study) -> None:
    [issue] = study.check(weak(study.problem))["issues"]
    bad = marking(
        lost("Introduction", 2, issue["id"]),
        lost("Introduction", 1, None),  # No weak point
        lost("Methodology", 1, str(uuid4())),  # One that does not exist
        lost("Methodology", 0.3, issue["id"]),
        lost("Writing style", 4, issue["id"]),  # More than it has
        lost("Results and discussion", 5, issue["id"]),  # Not there yet
    )
    seen = inspect(study, bad, bad)
    assert "loses more marks than it has" in study.claude.asked[-1]["question"]
    assert [x["marks"] for p in seen["score"]["parts"] for x in p["losses"]] == [2]
    assert seen["score"]["awarded"] == 57
    inspect(study, marking())
    now = study.client.get(f"{study.document}/inspection").json()
    assert now["score"]["score"] == 100
    assert [o["score"] for o in now["older"]] == [96.61]


def add(study: Study, *items: dict[str, Any]) -> list[dict[str, Any]]:
    made = study.client.post(f"{study.at}/orders", json={"items": list(items)})
    assert made.status_code == 201, made.text
    return made.json()["items"]


def changes(study: Study, item: dict[str, Any]) -> list[dict[str, Any]]:
    return study.client.get(f"{study.at}/orders/{item['id']}").json()["changes"]


def change(study: Study, item: dict[str, Any], **other: Any) -> dict[str, Any]:
    names = ("comment", "section_id", "received_on", "reply")
    body = {n: item[n] for n in names} | other
    match = {"If-Match": str(item["row_version"])}
    done = study.client.put(f"{study.at}/orders/{item['id']}", json=body, headers=match)
    assert done.status_code == 200, done.text
    return done.json()


def test_comments_are_only_open_or_resolved(study: Study) -> None:
    pasted = {"text": "1. Improve the problem statement.\n2. Explain the sampling."}
    found = study.client.post(f"{study.at}/orders/separate", json=pasted).json()["comments"]
    first, second = add(study, *({"comment": c} for c in found))
    assert (first["number"], first["status"], second["number"]) == (1, "open", 2)
    refused = study.client.post(f"{study.at}/orders/{first['id']}/resolve")
    assert refused.json()["type"] == "needs_reply"
    first = change(study, first, section_id=study.problem, reply="I added the numbers.")
    study.write(study.problem, PROBLEM, "In all, 12 of 15 are dry.")
    done = study.client.post(f"{study.at}/orders/{first['id']}/resolve").json()
    assert done["status"] == "resolved"
    made = changes(study, done)
    assert made[0]["after"] == ["In all, 12 of 15 are dry."]
    study.write(study.problem, "Something else.")
    items = study.client.get(f"{study.at}/orders").json()["items"]
    assert [i["number"] for i in items] == [2, 1], "Open ones stay at the top"
    assert changes(study, items[1]) == made, "As it was when it was resolved"
    late = {"If-Match": str(first["row_version"])}
    body = {"comment": "x", "section_id": None, "received_on": None, "reply": "y"}
    assert (
        study.client.put(f"{study.at}/orders/{first['id']}", json=body, headers=late).json()["type"]
        == "changed_elsewhere"
    )
    [again, *_] = [
        i for i in add(study, {"comment": "Improve your problem statement!"}) if i["number"] == 3
    ]
    assert again["like_number"] == 1


def test_a_comment_is_answered_after_approval(study: Study) -> None:
    [item] = add(study, {"comment": "Say what is not known.", "section_id": study.problem})
    new = "Most wells are dry, and nobody knows why."
    answer = SolutionWithReply(
        **fix(study.problem, new).model_dump(), reply="Thank you. I said it in The problem."
    )
    study.claude.answers = [answer]
    made = study.client.post(f"{study.document}/orders/{item['id']}/solution")
    assert made.status_code == 202, made.text
    study.post.deliver()
    at = f"{study.at}/solutions/{made.json()['id']}"
    ready = study.client.get(at).json()
    assert [c["target_kind"] for c in ready["changes"]] == ["section", "feedback_item"]
    assert study.client.get(f"{study.at}/orders").json()["items"][0]["reply"] is None
    assert study.decide(ready["id"], "approve").json()["status"] == "applied"
    [item] = study.client.get(f"{study.at}/orders").json()["items"]
    assert (item["reply"], item["status"]) == (answer.reply, "open")
    [changed] = changes(study, item)
    assert (changed["before"], changed["after"]) == ([PROBLEM], [new])
    study.client.post(f"{study.at}/orders/{item['id']}/resolve")
    assert study.decide(ready["id"], "undo").status_code == 200
    [item] = study.client.get(f"{study.at}/orders").json()["items"]
    assert (item["reply"], item["status"], changes(study, item)) == (None, "open", [])
    assert study.words(study.problem) == [PROBLEM]


def test_a_reply_written_after_approval_is_kept_when_it_is_undone(study: Study) -> None:
    [item] = add(study, {"comment": "Say what is not known.", "section_id": study.problem})
    answer = SolutionWithReply(**fix(study.problem, "New.").model_dump(), reply="BRAINS wrote it.")
    study.claude.answers = [answer]
    made = study.client.post(f"{study.document}/orders/{item['id']}/solution").json()["id"]
    study.post.deliver()
    study.decide(made, "approve")
    [item] = study.client.get(f"{study.at}/orders").json()["items"]
    change(study, item, reply="I wrote this one myself.")
    assert study.decide(made, "undo").json()["type"] == "changed_since"
    back = study.decide(made, "undo", anyway=True)
    assert back.status_code == 200, back.text
    [item] = study.client.get(f"{study.at}/orders").json()["items"]
    assert item["reply"] is None
    kept = study.client.get(f"{study.at}/solutions/{back.json()['id']}").json()["changes"]
    assert {"reply": "I wrote this one myself."} in [c["before"] for c in kept]


def test_no_other_person_reaches_them(study: Study, researcher: Researcher, boss: Boss) -> None:
    [item] = add(study, {"comment": "Say more."})
    other = researcher(f"other-{uuid4().hex[:8]}@example.com")
    for method, place in (
        ("get", f"{study.at}/orders"),
        ("post", f"{study.at}/orders/{item['id']}/resolve"),
        ("get", f"{study.document}/inspection"),
        ("post", f"{study.document}/inspection"),
        ("post", f"{study.document}/orders/{item['id']}/solution"),
    ):
        assert other.request(method, place).status_code == 404, place
    for place in (f"{study.at}/orders", f"{study.document}/inspection"):
        seen = boss.client.get(place.replace("/api/v1", "/api/look/api/v1", 1))
        assert seen.json() == study.client.get(place).json()


def test_an_old_score_is_never_shown_as_the_newest(study: Study) -> None:
    study.check()
    made = 0

    def begin(n: int) -> None:
        nonlocal made
        made = n
        study.claude.answers = [marking()]
        assert study.client.post(f"{study.document}/inspection").status_code == 202

    def look() -> dict[str, Any]:
        return study.client.get(f"{study.document}/inspection").json() | {"made": made}

    seen = while_it_finishes(study.post, begin, look)
    assert len(seen) > 3
    for one in seen:
        shown = bool(one["score"]) + len(one["older"])
        assert one["being_marked"] or shown == min(one["made"], 20), one
