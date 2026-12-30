"""BRAINS as the browser tests start it: the same app and worker, with a small invented world in
place of the source suppliers. Nothing leaves this PC, and the live app has no switch for this.

uvicorn browser_for_tests:site        celery -A browser_for_tests worker"""

from modules.references import checking, search
from modules.references.replies_for_tests import (
    DEEP_CROSSREF,
    DEEP_OPENALEX,
    DEEP_SCHOLAR,
    ILEAL_CROSSREF,
    ILEAL_OPENALEX,
    World,
    crossref,
    openalex,
)


def _abstract(words: str) -> dict[str, list[int]]:
    index: dict[str, list[int]] = {}
    for n, word in enumerate(words.split()):
        index.setdefault(word, []).append(n)
    return index


WELLS = ("10.5555/dry", "Dry wells in Dodoma after five years", 2020)
PUMPS = ("10.5555/pumps", "Hand pumps and dry wells in Kenya", 2018)
WORLD = World(
    openalex=[
        openalex(
            "W1",
            *WELLS,
            ["Asha Komba"],
            abstract_inverted_index=_abstract(
                "We visited 200 wells. Forty percent of the wells in Dodoma were dry after five "
                "years. Most had no trained keeper."
            ),
        ),
        openalex(
            "W2",
            *PUMPS,
            ["Peter Otieno", "Mary Wanjiru"],
            abstract_inverted_index=_abstract(
                "We followed 90 pumps in Kitui. A quarter of them had stopped within three years."
            ),
        ),
        DEEP_OPENALEX,
        ILEAL_OPENALEX,
    ],
    crossref=[
        crossref(*WELLS, [("Asha", "Komba")]),
        crossref(*PUMPS, [("Peter", "Otieno"), ("Mary", "Wanjiru")]),
        DEEP_CROSSREF,
        ILEAL_CROSSREF,
    ],
    scholar=[DEEP_SCHOLAR],
)
search.all_suppliers = checking.all_suppliers = lambda: WORLD.suppliers

from main import app as site  # noqa: E402
from worker import app as app  # noqa: E402

__all__ = ["app", "site"]
