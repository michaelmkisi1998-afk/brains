"""Export a document to Word and PDF with page numbers that agree."""

from dataclasses import dataclass
from io import BytesIO

from pypdf import PdfReader

from core.sandbox import docx_to_pdf
from modules.documents.schemas import DocumentContent
from modules.exports.builder import Built, build_docx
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


def _find(pdf: bytes, built: Built) -> tuple[dict[str, int], dict[str, str]]:
    reader = PdfReader(BytesIO(pdf))
    targets = {name.lstrip("/"): d for name, d in reader.named_destinations.items()}

    def page(name: str) -> int:
        number = reader.get_destination_page_number(targets[name])
        if number is None:
            raise ValueError(f"No page found for {name}")
        return number + 1

    pages = {mark.name: page(mark.name) for mark in built.marks}
    starts = [(page(r.name), r.style) for r in built.restarts]
    labels: dict[str, str] = {}
    for name, at in pages.items():
        first, style = max(s for s in starts if s[0] <= at)
        labels[name] = _number(at - first + 1, style)
    return pages, labels


def export(content: DocumentContent, rules: FormatRules) -> Export:
    built = build_docx(content, rules, for_pdf=True)
    pdf = docx_to_pdf(built.docx)
    pages, labels = _find(pdf, built)
    for _ in range(2):  # Writing the numbers in could, rarely, move a page.
        built = build_docx(content, rules, labels, for_pdf=True)
        pdf = docx_to_pdf(built.docx)
        pages, again = _find(pdf, built)
        if again == labels:
            word = build_docx(content, rules, labels)
            return Export(word.docx, pdf, pages, labels)
        labels = again
    raise ValueError("The page numbers did not settle")
