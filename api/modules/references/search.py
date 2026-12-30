"""Asking all suppliers at once. If one is down, the others still answer, and the reply names it."""

from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass

from core.problems import Problem
from modules.references import web
from modules.references.crossref import Crossref
from modules.references.matching import grouped, merged
from modules.references.openalex import OpenAlex
from modules.references.schemas import Found, Missing, Work, doi_in
from modules.references.semantic_scholar import SemanticScholar
from modules.references.suppliers import MOST_WORKS, Supplier, search_words


def all_suppliers() -> list[Supplier]:
    return [OpenAlex(), Crossref(), SemanticScholar()]


@dataclass(frozen=True)
class Answers:
    works: list[list[Work]]
    """One list for each supplier that answered."""
    missing: list[Missing]


def ask_all(suppliers: Sequence[Supplier], question: Callable[[Supplier], list[Work]]) -> Answers:
    works: list[list[Work]] = []
    missing: list[Missing] = []
    pool = ThreadPoolExecutor(max_workers=max(len(suppliers), 1))
    try:
        asked = [(s, pool.submit(question, s)) for s in suppliers]
        wait([f for _, f in asked], timeout=web.MOST_SECONDS + 2)
        for supplier, future in asked:
            if not future.done():
                missing.append(Missing(supplier=supplier.name, reason="slow"))
                continue
            try:
                works.append(future.result())
            except web.NoAnswer as e:
                missing.append(Missing(supplier=supplier.name, reason=e.reason))
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    return Answers(works, missing)


def search(about: str, most: int = 20, suppliers: Sequence[Supplier] | None = None) -> Found:
    """Up to 27 seconds, so a job or a request that may wait. Only `about` leaves BRAINS."""
    plain = search_words(about)
    if len(plain) < 3:
        raise Problem(
            422, "search_too_short", "Type what to look for", "Use a few words about your topic."
        )
    most = max(1, min(most, MOST_WORKS))
    got = ask_all(
        all_suppliers() if suppliers is None else suppliers, lambda s: s.search(plain, most)
    )
    return Found(works=[merged(g) for g in grouped(got.works)][:most], missing=got.missing)


def look_up(doi: str, suppliers: Sequence[Supplier] | None = None) -> Found:
    """One work, or none if nobody who answered has it."""
    known = doi_in(doi)
    if not known:
        raise Problem(
            422, "not_a_doi", "That is not a DOI", "A DOI starts with 10., such as 10.1000/182."
        )
    got = by_doi(known, all_suppliers() if suppliers is None else suppliers)
    group = [w for works in got.works for w in works]
    return Found(works=[merged(group)] if group else [], missing=got.missing)


def by_doi(doi: str, suppliers: Sequence[Supplier]) -> Answers:
    def ask(supplier: Supplier) -> list[Work]:
        work = supplier.look_up(doi)
        # An answer about another DOI is no answer to this question.
        return [work] if work and work.doi == doi else []

    return ask_all(suppliers, ask)
