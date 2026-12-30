"""References in the text and in the list, in the style that the university asks for. Both come back
as runs, the same as in any paragraph of a document."""

from collections.abc import Mapping, Sequence
from typing import Literal

from pydantic import BaseModel

from modules.documents.schemas import Run
from modules.references import vancouver
from modules.references.apa import Apa
from modules.references.schemas import Details

Style = Literal["apa", "vancouver"]


class Cited(BaseModel):
    key: str
    locator: str = ""
    """The place in the source, as it should be printed, such as "p. 23"."""


class Listed(BaseModel):
    key: str
    number: int | None = None
    """For Vancouver. It belongs in the paragraph's marker, not in its text."""
    runs: list[Run]


def _numbers(order: Sequence[str]) -> dict[str, int]:
    return {key: i for i, key in enumerate(dict.fromkeys(order), 1)}


def reference_list(
    style: Style, library: Mapping[str, Details], order: Sequence[str]
) -> list[Listed]:
    """`order` has the key of each source that the text cites, in the order of the text. Sources
    that are not in it are not listed."""
    if style == "vancouver":
        return [
            Listed(key=key, number=number, runs=vancouver.entry(library[key]).runs)
            for key, number in _numbers(order).items()
        ]
    apa = Apa({key: library[key] for key in order})
    return [Listed(key=key, runs=apa.entry(key).runs) for key in apa.order]


def in_text(
    style: Style,
    library: Mapping[str, Details],
    order: Sequence[str],
    cited: Sequence[Cited],
    narrative: bool = False,
) -> list[Run]:
    """One citation, of one source or more. `narrative` is for a name inside the sentence, such as
    Mushi (2019). Vancouver has only the number then."""
    if style == "vancouver":
        numbers = _numbers(order)
        return vancouver.in_text([(numbers[c.key], c.locator) for c in cited]).runs
    apa = Apa({key: library[key] for key in order})
    return apa.in_text([(c.key, c.locator) for c in cited], narrative).runs
