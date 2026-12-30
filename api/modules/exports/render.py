"""Export a document to Word and PDF with page numbers that agree."""

from dataclasses import dataclass
from io import BytesIO

from pypdf import PdfReader

from core.sandbox import docx_to_pdf
from modules.documents.schemas import DocumentContent
from modules.exports.builder import Built, Extra, build_docx
from modules.rule_pack.schemas import FormatRules

ROMAN = [
    *((1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"), (50, "l")),
    *((40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")),
]


@dataclass(frozen=True)
class Export:
    docx: bytes
    pdf: bytes
    pages: dict[str, int]
    """The PDF page of each mark, counted from 1."""
    labels: dict[str, str]
    """The page number printed on that page."""
    numbers: list[str]
    """The page number that every page should have, in order."""
    front: int
    """How many pages come before the body."""


def _number(count: int, style: str) -> str:
    if style == "none":
        return ""
    if style == "arabic":
        return str(count)
    out = ""
    for value, letters in ROMAN:
        out += letters * (count // value)
        count %= value
    return out


def _find(pdf: bytes, built: Built) -> tuple[dict[str, int], dict[str, str], list[str], list[int]]:
    reader = PdfReader(BytesIO(pdf))
    targets = {name.lstrip("/"): d for name, d in reader.named_destinations.items()}

    def page(name: str) -> int:
        number = reader.get_destination_page_number(targets[name])
        if number is None:
            raise ValueError(f"No page found for {name}")
        return number + 1

    pages = {name: page(name) for name in [*(m.name for m in built.marks), *built.changed]}
    starts = [(page(r.name), r.style) for r in built.restarts]

    def label(at: int) -> str:
        first, style = max((s for s in starts if s[0] <= at), default=(1, "none"))
        return _number(at - first + 1, style)

    numbers = [label(n + 1) for n in range(len(reader.pages))]
    labels = {name: numbers[at - 1] for name, at in pages.items()}
    return pages, labels, numbers, [at for at, _ in starts]


def export(content: DocumentContent, rules: FormatRules, extra: Extra | None = None) -> Export:
    built = build_docx(content, rules, for_pdf=True, extra=extra)
    pdf = docx_to_pdf(built.docx)
    _, labels, _, _ = _find(pdf, built)
    for _ in range(2):  # Writing the numbers in could, rarely, move a page.
        built = build_docx(content, rules, labels, for_pdf=True, extra=extra)
        pdf = docx_to_pdf(built.docx)
        pages, again, numbers, starts = _find(pdf, built)
        if again == labels:
            word = build_docx(content, rules, labels, extra=extra)
            has_front = content.sections[0].part == "front"
            front = starts[1] - 1 if has_front and len(starts) > 1 else 0
            return Export(word.docx, pdf, pages, labels, numbers, front)
        labels = again
    raise ValueError("The page numbers did not settle")
