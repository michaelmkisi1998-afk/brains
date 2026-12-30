"""The same work from two suppliers becomes one."""

from collections.abc import Iterable, Sequence
from typing import Any

from modules.references.names import close, same_person
from modules.references.schemas import Details, SupplierName, Work

BEST_FIRST: tuple[SupplierName, ...] = ("crossref", "openalex", "semantic_scholar")
"""Crossref has what the publisher itself wrote, with family names apart from first names."""


def same_work(one: Work, two: Work) -> bool:
    if one.doi and two.doi:
        return one.doi == two.doi
    if not close(one.title, two.title):
        return False
    if one.year is None or two.year is None or abs(one.year - two.year) > 1:
        return False
    return bool(one.authors and two.authors) and (
        same_person(one.authors[0], two.authors[0]) or same_person(two.authors[0], one.authors[0])
    )


def grouped(lists: Iterable[Sequence[Work]]) -> list[list[Work]]:
    """Each group is one work. Those that the suppliers put first come first."""
    ranked = [(rank, work) for works in lists for rank, work in enumerate(works)]
    # Those with a DOI first, so that one without joins a group and never starts a second one.
    ranked.sort(key=lambda r: (not r[1].doi, r[0]))
    groups: list[tuple[float, list[Work]]] = []
    for rank, work in ranked:
        score = 1 / (20 + rank)
        for i, (total, group) in enumerate(groups):
            if any(same_work(work, other) for other in group):
                more = 0 if any(work.records.keys() & g.records.keys() for g in group) else score
                groups[i] = (total + more, [*group, work])
                break
        else:
            groups.append((score, [work]))
    return [group for _, group in sorted(groups, key=lambda g: -g[0])]


def merged(group: Sequence[Work]) -> Work:
    """Each fact comes from the best supplier that has it, and `sources` says which one it was."""
    works = sorted(group, key=lambda w: min(BEST_FIRST.index(s) for s in w.records))
    facts: dict[str, Any] = {}
    sources: dict[str, SupplierName] = {}
    records: dict[SupplierName, str] = {}
    for work in works:
        records = {**work.records, **records}
        for name, supplier in work.sources.items():
            if name not in facts:
                facts[name], sources[name] = getattr(work, name), supplier
    # A volume of one supplier and pages of another may be of two printings of the work.
    first = next((w for w in works if w.volume or w.pages or w.article_number), None)
    for name in ("volume", "issue", "pages", "article_number"):
        if first and first.sources.get(name) != sources.get(name):
            facts.pop(name, None)
            sources.pop(name, None)
            if value := getattr(first, name):
                facts[name], sources[name] = value, first.sources[name]
    known = next((w for w in works if w.type != "other"), works[0])
    facts["type"], sources["type"] = known.type, known.sources["type"]
    # One supplier that knows of a retraction is enough to warn.
    if warned := next((w for w in works if w.retracted), None):
        facts["retracted"], sources["retracted"] = True, warned.sources["retracted"]
    return Work(**facts, records=records, sources=sources)


def details_of(work: Work) -> Details:
    """Only what a reference list needs."""
    return Details(**{name: getattr(work, name) for name in Details.model_fields})
