"""Every university rule is data with proof: a source, a page, a year and the exact words."""

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from modules.rule_pack.schemas import FormatRules

FOLDER = Path(__file__).parent / "packs"
FILES = sorted(FOLDER.glob("*.json"))
SCHOOLS = {
    "UDSM",
    "SUA",
    "SUZA",
    "UDOM",
    "MUHAS",
    "NM-AIST",
    "Mzumbe",
    "ARU",
    "SAUT",
    "TUMA",
    "CUHAS",
}

APPLIES_TO = {"all", "proposal", "dissertation", "undergraduate", "masters", "phd"}
RULE_FIELDS = {
    "key",
    "category",
    "applies_to",
    "value",
    "source_url",
    "source_page",
    "document_year",
    "checked_on",
    "words",
}

# Numbers: the smallest and largest sensible value.
NUMBERS: dict[str, tuple[str, float, float]] = {
    "paper_width_cm": ("format", 10, 30),
    "paper_height_cm": ("format", 15, 45),
    "font_size_pt": ("format", 10, 14),
    "line_spacing": ("format", 1, 2),
    "margin_left_cm": ("format", 1.5, 5),
    "margin_right_cm": ("format", 1.5, 5),
    "margin_top_cm": ("format", 1.5, 5),
    "margin_bottom_cm": ("format", 1.5, 5),
    "most_pages": ("length", 10, 500),
    "least_pages": ("length", 5, 300),
    "most_words": ("length", 5_000, 120_000),
    "abstract_words": ("length", 100, 1_000),
    "similarity_limit_percent": ("similarity", 5, 50),
}
WHOLE = {
    "most_pages",
    "least_pages",
    "most_words",
    "abstract_words",
    "similarity_limit_percent",
}
CHOICES: dict[str, tuple[str, set[Any]]] = {
    "font": ("format", {"Times New Roman"}),
    "justify": ("format", {True, False}),
    "front_page_numbers": ("format", {"roman", "arabic", "none"}),
    "body_page_numbers": ("format", {"arabic", "none"}),
    "chapter_layout": ("structure", {"five", "six"}),
    "citation_style": ("structure", {"apa", "vancouver"}),
    "language": ("structure", {"en-GB"}),
    "viva_required": ("viva", {True}),
    "manuscript": ("manuscript", {"required", "encouraged", "appendix"}),
}


def read(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def rules_of(pack: dict[str, Any], *applies_to: str) -> dict[str, Any]:
    """The values for one kind of work. A later name in the list beats an earlier one."""
    return {
        rule["key"]: rule["value"]
        for name in applies_to
        for rule in pack["rules"]
        if rule["applies_to"] == name
    }


def check_value(key: str, category: str, value: Any) -> None:
    if key in NUMBERS:
        expected, least, most = NUMBERS[key]
        assert type(value) in ((int,) if key in WHOLE else (int, float)), (key, value)
        assert least <= value <= most, (key, value)
    elif key in CHOICES:
        expected, allowed = CHOICES[key]
        # 1 == True in Python, so the type is compared as well.
        assert any(type(value) is type(item) and value == item for item in allowed), (key, value)
    else:
        assert key == "mark_sheet", f"unknown key {key}"
        expected = "mark_sheet"
        assert len(value) >= 5
        for row in value:
            assert set(row) == {"part", "marks"}
            assert isinstance(row["part"], str)
            assert row["part"].strip()
            assert type(row["marks"]) is int
            assert row["marks"] > 0
        assert len({row["part"] for row in value}) == len(value)
        assert sum(row["marks"] for row in value) == 100
    assert category == expected, (key, category)


def test_there_is_a_file_for_the_common_pack_and_each_school_read():
    assert {path.stem for path in FILES} == {"common"} | {name.lower() for name in SCHOOLS}


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.stem)
def test_a_pack_is_well_formed(path: Path):
    pack = read(path)
    assert set(pack) == {"school", "version", "rules"}
    date.fromisoformat(pack["version"])
    if path.stem == "common":
        assert pack["school"] is None
    else:
        assert set(pack["school"]) == {"name", "short_name"}
        assert pack["school"]["name"].strip()
        assert pack["school"]["short_name"] in SCHOOLS
        assert pack["school"]["short_name"].lower() == path.stem

    assert pack["rules"]
    for rule in pack["rules"]:
        assert set(rule) == RULE_FIELDS, rule["key"]
        assert rule["applies_to"] in APPLIES_TO, rule["key"]
        check_value(rule["key"], rule["category"], rule["value"])
    names = [(rule["key"], rule["applies_to"]) for rule in pack["rules"]]
    assert len(names) == len(set(names))


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.stem)
def test_every_rule_has_its_proof(path: Path):
    for rule in read(path)["rules"]:
        key = rule["key"]
        if path.stem == "common":
            assert rule["source_url"] is None, key
            assert rule["source_page"].startswith("RULE-PACK.md section "), key
        else:
            assert rule["source_url"].startswith("https://"), key
            assert "PDF page" in rule["source_page"], key
        assert type(rule["document_year"]) is int, key
        assert 2015 <= rule["document_year"] <= 2026, key
        assert date.fromisoformat(rule["checked_on"]) <= date.fromisoformat(read(path)["version"])
        words = rule["words"]
        assert words == words.strip(), key
        assert 10 <= len(words) <= 300, key


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.stem)
def test_the_school_format_on_top_of_the_common_one_is_complete(path: Path):
    common = rules_of(read(FOLDER / "common.json"), "all")
    pack = read(path)
    for kind in ("proposal", "dissertation"):
        for level in ("undergraduate", "masters", "phd"):
            merged = common | rules_of(pack, "all", level, kind)
            FormatRules.model_validate(
                {key: merged[key] for key in FormatRules.model_fields}, strict=True
            )


def test_the_common_pack_keeps_the_approved_values():
    pack = read(FOLDER / "common.json")
    approved_format = json.loads(
        (Path(__file__).parent / "common_format.json").read_text(encoding="utf-8")
    )
    assert rules_of(pack, "all") == approved_format | {
        "abstract_words": 300,
        "chapter_layout": "five",
        "citation_style": "apa",
        "language": "en-GB",
        "mark_sheet": [
            {"part": "Title, abstract, front pages", "marks": 5},
            {"part": "Introduction", "marks": 11},
            {"part": "Literature review", "marks": 10},
            {"part": "Methodology", "marks": 19},
            {"part": "Results and discussion", "marks": 30},
            {"part": "Conclusions and recommendations", "marks": 11},
            {"part": "References and appendices", "marks": 6},
            {"part": "Writing style", "marks": 3},
            {"part": "Originality", "marks": 5},
        ],
        "similarity_limit_percent": 20,
        "viva_required": True,
        "manuscript": "encouraged",
    }
    assert rules_of(pack, "proposal") == {"most_pages": 20}
    assert rules_of(pack, "masters") == {"most_pages": 100}
