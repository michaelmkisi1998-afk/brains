"""Searches hold a part of the server while suppliers answer, so only a few may run at once."""

import time

import pytest
from pydantic import ValidationError

from core.database import new_id
from core.problems import Problem
from modules.references import service
from modules.references.library import NewReference
from modules.references.schemas import Details, doi_in


def test_one_search_for_each_person_and_a_few_for_everyone() -> None:
    people = [new_id() for _ in range(service.MOST_SEARCHING + 1)]
    turns = [service.a_turn(p) for p in people]
    for turn in turns[:-1]:
        turn.__enter__()
    with pytest.raises(Problem) as said, turns[-1]:
        pass
    assert "Many people" in said.value.title
    for turn in turns[1:-1]:
        turn.__exit__(None, None, None)
    with pytest.raises(Problem) as said, service.a_turn(people[0]):
        pass
    assert "last search" in said.value.title
    turns[0].__exit__(None, None, None)
    with pytest.raises(ValueError, match="broken"), service.a_turn(people[0]):
        raise ValueError("broken")
    with service.a_turn(people[0]):  # A search that failed gives its turn back too.
        pass


def test_a_doi_of_a_thousand_brackets_is_no_doi() -> None:
    began = time.monotonic()
    assert doi_in("10.1000/a" + ")" * 59_000) == ""
    assert doi_in("(see 10.1000/a(b)c).") == "10.1000/a(b)c"
    with pytest.raises(ValidationError, match="too long for a DOI"):
        NewReference(details=Details(title="Wells", doi="10.1000/a" + ")" * 400))
    assert time.monotonic() - began < 1
