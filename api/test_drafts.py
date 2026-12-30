"""Drafting a part of a chapter, on a real database. Claude's answers are written here."""

from typing import Any

import pytest
from sqlalchemy import Engine, text

import study_for_tests
import test_claims
from modules.reports.schemas import Drafted
from study_for_tests import AIM, Study

pytestmark = [pytest.mark.database, pytest.mark.usefixtures("bucket")]
claude, study, source = study_for_tests.claude, study_for_tests.study, test_claims.source


def objective(study: Study) -> str:
    details = {"scope": "specific"}
    body = {"kind": "objective", "content": "To count dry wells.", "details": details}
    return study.client.post(f"{study.at}/research", json=body).json()["id"]


def ask(study: Study, **body: Any) -> dict[str, Any]:
    at = f"{study.document}/sections/{study.aims}/draft"
    made = study.client.post(at, json={"part": "empirical_review"} | body)
    assert made.status_code == 202, made.text
    study.post.deliver()
    return study.client.get(f"{study.at}/solutions/{made.json()['id']}").json()


def link(study: Study, source: str, *objectives: str) -> None:
    now = study.client.get(f"{study.at}/references/{source}").json()
    body = {"details": now["details"], "region": now["region"], "objective_ids": objectives}
    match = {"If-Match": str(now["row_version"])}
    done = study.client.put(f"{study.at}/references/{source}", json=body, headers=match)
    assert done.status_code == 200, done.text


def test_a_draft_cites_only_the_library_and_waits_for_approval(study: Study, source: str) -> None:
    aim = objective(study)
    link(study, source, aim)
    invented = Drafted(paragraphs=["Of all wells, 73% are dry (Moshi, 2018)."], missing=[])
    good = Drafted(
        paragraphs=[f"In Dodoma, forty percent of the wells were dry [[ref:{source}]]."],
        missing=["A study from another region would help."],
    )
    study.claude.answers = [invented, good]
    made = ask(study, objective_id=aim)
    assert (made["status"], made["kind"]) == ("ready", "draft"), made
    assert "Moshi" in study.claude.asked[1]["question"], "It was told what was wrong"
    assert study.words(study.aims)[0] == AIM, "Nothing is changed yet"
    assert "another region" in made["remaining_weakness"]
    assert "from the rest of Africa" in made["remaining_weakness"]

    assert study.decide(made["id"], "approve").status_code == 200
    line = "In Dodoma, forty percent of the wells were dry (Komba, 2020)."
    assert study.words(study.aims) == [line]
    [claim] = study.client.get(f"{study.document}/claims").json()["claims"]
    assert claim["sources"][0]["reference_id"] == source
    assert claim["sources"][0]["warning"], "A draft is not yet a checked claim"


def test_the_researchers_wish_reaches_claude_but_no_job(
    study: Study, source: str, owner: Engine
) -> None:
    aim = objective(study)
    link(study, source, aim)
    study.claude.answers = [Drafted(paragraphs=["Wells run dry in Dodoma."], missing=[])]
    wish = "Write mostly about shallow wells."
    assert ask(study, objective_id=aim, note=wish)["status"] == "ready"
    assert wish in str(study.claude.asked[-1])
    with owner.connect() as c:
        kept = c.execute(text("SELECT count(*) FROM jobs WHERE input::text LIKE '%shallow%'"))
        assert kept.scalar_one() == 0, "Jobs have no row security, so they hold only IDs"


def test_a_draft_that_invents_twice_is_not_kept(study: Study, source: str) -> None:
    aim = objective(study)
    link(study, source, aim)
    study.claude.answers = [Drafted(paragraphs=["Of all wells, 73% are dry."], missing=[])] * 2
    made = ask(study, objective_id=aim)
    assert made["status"] == "failed"
    assert made["error"]
    assert made["changes"] == []


def test_a_part_with_nothing_to_stand_on_is_refused(study: Study, source: str) -> None:
    aim = objective(study)
    at = f"{study.document}/sections/{study.aims}/draft"
    body = {"part": "empirical_review", "objective_id": aim}
    assert study.client.post(at, json=body).json()["type"] == "not_ready", "No source is linked"
    refused = study.client.post(at, json={"part": "analysis"})
    assert (refused.status_code, refused.json()["type"]) == (409, "not_ready")
    listed = {p["key"]: p for p in study.client.get(f"{study.at}/drafts").json()}
    assert listed["analysis"]["needs"] == ["a locked analysis plan"]
    assert listed["significance"]["ready"] is True
