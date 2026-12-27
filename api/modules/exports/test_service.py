import re
from io import BytesIO

import pytest
from pypdf import PdfReader

from modules.exports.service import _number, export  # pyright: ignore[reportPrivateUsage]
from modules.exports.test_builder import content
from modules.exports.test_builder import rules as rules
from modules.rule_pack.schemas import FormatRules


@pytest.mark.sandbox
def test_contents_list_agrees_with_the_real_pdf_pages(rules: FormatRules) -> None:
    result = export(content(), rules)
    pdf = PdfReader(BytesIO(result.pdf))
    assert result.labels == {
        "brains1": "i",
        "brains2": "1",
        "brains3": "1",
        "brains4": "2",
        "brains5": "3",
    }
    for mark, words in {"brains2": "ONE", "brains3": "Table 1", "brains4": "TWO"}.items():
        assert words in pdf.pages[result.pages[mark] - 1].extract_text()
    first = pdf.pages[0].extract_text()
    printed = dict(re.findall(r"^(CONTENTS|ONE|TWO|2\.1 Wide)[ .]+(\w+)$", first, re.MULTILINE))
    assert printed == {"CONTENTS": "i", "ONE": "1", "TWO": "2", "2.1 Wide": "3"}


def test_roman_numbers() -> None:
    assert [_number(n, "roman") for n in (1, 4, 9, 14, 40)] == ["i", "iv", "ix", "xiv", "xl"]
