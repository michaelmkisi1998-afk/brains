"""Whether sources say what the text says, on a real database. Claude's answers are written here."""

from typing import Any

import pytest
from sqlalchemy import Engine, text

import study_for_tests
from conftest import Post, Researcher
from core.database import new_id
from core.models import File
from finishing_for_tests import while_it_finishes
from modules.documents import service as documents
from modules.documents.schemas import Heading, Paragraph
from modules.exports import test_exports
from modules.references import checking, claims
from modules.references.claim_schemas import SourceVerdict, Verdicts
from modules.references.replies_for_tests import World, openalex
from study_for_tests import Study

pytestmark = [pytest.mark.database, pytest.mark.usefixtures("bucket")]
claude, study = study_for_tests.claude, study_for_tests.study
seen = test_exports.seen
TITLE = "Dry wells in Dodoma after five years"
SAYS = "Forty percent of the wells in Dodoma were dry after five years."
CLAIM = "Forty percent of wells are dry after five years."


def said(verdict: str, quote: str | None = None) -> Verdicts:
    one = {"claim_id": "C1", "verdict": verdict, "quote": quote, "explanation": "It says so."}
    return Verdicts(verdicts=[SourceVerdict.model_validate(one)])


@pytest.fixture
def source(study: Study, monkeypatch: pytest.MonkeyPatch) -> str:
    """In the library, and real. The suppliers know its abstract."""
    index: dict[str, list[int]] = {}
    for n, word in enumerate(f"We counted. {SAYS}".split()):
        index.setdefault(word, []).append(n)
    work = openalex("W1", "10.5555/dry", TITLE, 2020, ["Asha Komba"], abstract_inverted_index=index)
    suppliers = World([work]).suppliers
    monkeypatch.setattr(checking, "all_suppliers", lambda: suppliers)
    details = {"title": TITLE, "authors": [{"family": "Komba", "given": "Asha"}], "year": 2020}
    made = study.client.post(f"{study.at}/references", json={"details": details})
    study.post.deliver()
    return made.json()["id"]


def cite(study: Study, source: str, claim: str = CLAIM) -> None:
    now = study.section(study.problem)
    mark = {"id": "c1", "sources": [{"reference_id": source}]}
    runs = [{"text": claim[:-1] + " "}, {"text": "(Komba, 2020)", "cite": mark}, {"text": "."}]
    blocks = [{"kind": "paragraph", "runs": runs}]
    body = {"heading": now["heading"], "level": 1, "blocks": blocks}
    match = {"If-Match": str(now["row_version"])}
    done = study.client.put(f"{study.document}/sections/{study.problem}", json=body, headers=match)
    assert done.status_code == 200, done.text


def look(study: Study) -> dict[str, Any]:
    [claim] = study.client.get(f"{study.document}/claims").json()["claims"]
    assert claim["section_name"] == "The problem"
    [one] = claim["sources"]
    return one | {"claim": claim["claim"]}


def check(study: Study, *answers: Any) -> dict[str, Any]:
    study.claude.answers = list(answers)
    asked = study.client.post(f"{study.document}/claims/check")
    assert asked.status_code == 202, asked.text
    study.post.deliver()
    assert study.claude.answers == [], "Every answer was used"
    return look(study)


def test_a_claim_shows_the_exact_words_that_carry_it(study: Study, source: str) -> None:
    cite(study, source)
    assert look(study)["warning"] == "Nobody has checked yet that the source says this."
    found = check(study, said("supported", SAYS))
    assert found["claim"] == CLAIM
    assert (found["verdict"], found["passage"], found["read_from"], found["warning"]) == (
        "supported",
        SAYS,
        "abstract",
        None,
    )
    assert SAYS in study.claude.asked[-1]["shared"]
    check(study)  # Nothing changed, so nothing is asked and nothing is paid.


def test_a_quotation_that_is_not_there_is_never_shown(study: Study, source: str) -> None:
    cite(study, source)
    invented = said("supported", "Ninety percent of the wells in Dodoma were dry")
    found = check(study, invented, invented)
    assert (found["verdict"], found["passage"]) == (None, None)
    shown = study.client.get(f"{study.document}/claims").json()
    assert shown["failed"]
    again = check(study, invented, said("not_supported"))
    assert again["warning"] == "The source does not say this."
    assert "Only the abstract was read" in again["explanation"]


def test_changed_words_must_be_checked_again(study: Study, source: str) -> None:
    cite(study, source)
    check(study, said("supported", SAYS))
    cite(study, source, "Ninety percent of wells are dry after five years.")
    assert look(study)["warning"] == "Nobody has checked yet that the source says this."


def test_a_source_that_nobody_read_says_so(study: Study, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(checking, "all_suppliers", lambda: World().suppliers)
    details = {"title": "A district report on wells that nobody lists", "year": 2020}
    made = study.client.post(f"{study.at}/references", json={"details": details}).json()
    study.post.deliver()
    cite(study, made["id"])
    assert "wrong or made up" in look(study)["warning"]
    study.client.post(f"{study.at}/references/{made['id']}/held", json={})
    found = check(study)
    assert (found["verdict"], found["passage"]) == ("no_full_text", None)
    assert "Send it as a PDF" in found["warning"]


def pdf(study: Study, owner: Engine) -> str:
    file, where = new_id(), study.at.rsplit("/", 1)[1]
    row = "INSERT INTO files (id, project_id, kind, storage_key, media_type, bytes, sha256, status)"
    row += " VALUES (:i, :p, 'original', :k, 'application/pdf', 1, sha256('x'), 'clean')"
    with owner.begin() as c:
        c.execute(text(row), {"i": file, "p": where, "k": f"files/{where}/{file}"})
    return str(file)


def test_a_pdf_completes_the_check(
    study: Study, source: str, owner: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    cite(study, source)
    check(study, said("not_supported"))
    file = pdf(study, owner)

    def kept(file: File) -> bytes:
        return b"pdf"

    def pages(data: bytes) -> list[tuple[int | None, str]]:
        return [(1, "Introduction"), (7, f"In all, {SAYS} That is much.")]

    monkeypatch.setattr(claims.files, "read_kept", kept)
    monkeypatch.setattr(documents, "pages_of", pages)
    held = study.client.post(f"{study.at}/references/{source}/held", json={"file_id": file})
    assert held.json()["verification"] == "verified", "It stays what the suppliers confirmed"
    found = check(study, said("supported", SAYS))
    assert (found["page"], found["read_from"], found["warning"]) == ("7", "full_text", None)


@pytest.mark.parametrize("readable", [True, False])
def test_the_same_pdf_is_never_paid_for_twice(
    study: Study, source: str, owner: Engine, monkeypatch: pytest.MonkeyPatch, readable: bool
) -> None:
    cite(study, source)
    file = pdf(study, owner)

    def kept(file: File) -> bytes:
        return b"pdf"

    def pages(data: bytes) -> list[tuple[int | None, str]]:
        if not readable:
            raise documents.CannotRead("empty")
        return [(1, "It is about something else.")]

    monkeypatch.setattr(claims.files, "read_kept", kept)
    monkeypatch.setattr(documents, "pages_of", pages)
    study.client.post(f"{study.at}/references/{source}/held", json={"file_id": file})
    assert check(study, said("not_supported"))["verdict"] == "not_supported"
    asked = len(study.claude.asked)
    check(study)
    assert len(study.claude.asked) == asked


def test_a_removed_source_leaves_a_warning(study: Study, source: str) -> None:
    cite(study, source)
    assert study.client.delete(f"{study.at}/references/{source}").status_code == 204
    assert look(study)["warning"] == "This source is not in your library any more."


def test_nothing_to_check_costs_nothing(study: Study) -> None:
    asked = study.client.post(f"{study.document}/claims/check")
    assert (asked.status_code, asked.json()["type"]) == (409, "nothing_cited")


def test_a_citation_looks_as_the_university_wants(study: Study, source: str) -> None:
    def shown(*cites: dict[str, Any]) -> list[str]:
        at = f"{study.document}/sections/{study.problem}/citations"
        got = study.client.post(at, json={"cites": cites})
        assert got.status_code == 200, got.text
        return ["".join(r["text"] for r in c["runs"]) for c in got.json()["cites"]]

    one = {"id": "c1", "sources": [{"reference_id": source, "locator": "p. 7"}]}
    named = {"id": "c2", "sources": [{"reference_id": source}], "narrative": True}
    lost = {"id": "c3", "sources": [{"reference_id": str(new_id())}]}
    assert shown(one, named, lost) == ["(Komba, 2020, p. 7)", "Komba (2020)", ""]
    chosen = study.client.put(f"{study.at}/rules/own/citation_style", json={"value": "vancouver"})
    assert chosen.status_code == 200, chosen.text
    assert shown(named, lost) == ["(1)", ""]


def test_citations_and_their_list_reach_the_files_in_the_style(
    researcher: Researcher, post: Post, seen: test_exports.Seen, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(checking, "all_suppliers", lambda: World([]).suppliers)
    client = researcher("export-cites@example.com")
    at, document, section = test_exports.written(client)
    ids: list[str] = []
    for family, title in (("Mushi", "Wells"), ("Ally", "Rain")):
        details = {"title": title, "authors": [{"family": family, "given": "Hawa"}], "year": 2021}
        ids.append(client.post(f"{at}/references", json={"details": details}).json()["id"])
    now = client.get(section).json()
    cite = {"id": "c1", "sources": [{"reference_id": i, "locator": ""} for i in ids]}
    runs = [{"text": "Wells are dry "}, {"text": "(old words)", "cite": cite}, {"text": "."}]
    body = {"heading": now["heading"], "level": 1, "blocks": [{"kind": "paragraph", "runs": runs}]}
    done = client.put(section, json=body, headers={"If-Match": str(now["row_version"])})
    assert done.status_code == 200, done.text
    test_exports.ask(client, document)
    post.deliver()
    [(content, _)] = seen
    lines = [
        "".join(run.text for run in block.runs)
        for part in content.sections
        for block in part.blocks
        if isinstance(block, Paragraph)
    ]
    assert lines == [
        "Wells are dry (Ally, 2021; Mushi, 2021).",
        "Ally, H. (2021). Rain.",
        "Mushi, H. (2021). Wells.",
    ]
    names = [b.text for s in content.sections for b in s.blocks if isinstance(b, Heading)]
    assert names[0] == "CHAPTER ONE"
    assert names[-1].casefold() == "references"


def test_an_unchecked_claim_is_never_shown_as_the_last_word(study: Study, source: str) -> None:
    def begin(n: int) -> None:
        cite(study, source, f"In village {n}, forty percent of wells are dry after five years.")
        study.claude.answers = [said("supported", SAYS)]
        assert study.client.post(f"{study.document}/claims/check").status_code == 202

    def look() -> dict[str, Any]:
        return study.client.get(f"{study.document}/claims").json()

    seen = while_it_finishes(study.post, begin, look)
    assert len(seen) > 3
    for one in seen:
        assert one["checking"] or one["claims"][0]["sources"][0]["verdict"] == "supported", one
