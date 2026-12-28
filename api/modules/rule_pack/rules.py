"""Which rule wins. The values live in data: packs/*.json and the researcher's own rules."""

from collections.abc import Iterable
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from core.problems import Problem
from modules.rule_pack.models import OwnRule, Rule
from modules.rule_pack.schemas import FormatRules, Kind, RuleShown, Source

Margin = Annotated[float, Field(ge=1, le=6)]
Pages = Annotated[int, Field(ge=1, le=1000)]


class Marks(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    part: Annotated[str, Field(min_length=1, max_length=200)]
    marks: Annotated[int, Field(gt=0, le=100)]


class Values(BaseModel):
    """Every rule BRAINS understands, and the values that make sense for it."""

    model_config = ConfigDict(extra="forbid", strict=True)

    paper_width_cm: Annotated[float, Field(ge=14, le=30)] = 21
    paper_height_cm: Annotated[float, Field(ge=20, le=45)] = 29.7
    # Only fonts whose letters are as wide in the PDF as in Word, so that the pages agree.
    font: Literal["Times New Roman", "Arial"] = "Times New Roman"
    font_size_pt: Annotated[float, Field(ge=8, le=16)] = 12
    line_spacing: Annotated[float, Field(ge=1, le=3)] = 1.5
    justify: bool = True
    margin_left_cm: Margin = 4
    margin_right_cm: Margin = 2.5
    margin_top_cm: Margin = 2.5
    margin_bottom_cm: Margin = 2.5
    front_page_numbers: Literal["roman", "arabic", "none"] = "roman"
    body_page_numbers: Literal["arabic", "none"] = "arabic"
    most_pages: Pages = 1
    least_pages: Pages = 1
    most_words: Annotated[int, Field(ge=500, le=200_000)] = 500
    abstract_words: Annotated[int, Field(ge=50, le=2000)] = 300
    similarity_limit_percent: Annotated[int, Field(ge=1, le=100)] = 20
    chapter_layout: Literal["five", "six"] = "five"
    citation_style: Literal["apa", "vancouver"] = "apa"
    language: Literal["en-GB", "en-US", "sw"] = "en-GB"
    viva_required: bool = True
    manuscript: Literal["required", "encouraged", "appendix", "none"] = "encouraged"
    mark_sheet: Annotated[list[Marks], Field(min_length=1, max_length=40)] = Field(
        default=[Marks(part="All", marks=100)]
    )

    @model_validator(mode="after")
    def _adds_up(self) -> "Values":
        if sum(m.marks for m in self.mark_sheet) != 100:
            raise ValueError("The marks must add up to 100")
        return self


CATEGORY = {
    **dict.fromkeys(FormatRules.model_fields, "format"),
    **dict.fromkeys(("most_pages", "least_pages", "most_words", "abstract_words"), "length"),
    **dict.fromkeys(("chapter_layout", "citation_style", "language"), "structure"),
    "mark_sheet": "mark_sheet",
    "similarity_limit_percent": "similarity",
    "viva_required": "viva",
    "manuscript": "manuscript",
}
LEVELS = {
    **{"certificate": "undergraduate", "diploma": "undergraduate"},
    **{"undergraduate": "undergraduate", "masters": "masters", "phd": "phd"},
}
ABOUT_THE_FINAL_WORK = {"length", "structure", "mark_sheet"}
"""What a school says of a master's or a PhD here is about the dissertation, not its proposal."""


def check_value(key: str, value: Any) -> None:
    if key not in CATEGORY:
        raise Problem(404, "unknown_rule", "There is no such rule")
    try:
        Values.model_validate({key: value})
    except ValidationError as error:
        raise Problem(
            422,
            "wrong_rule_value",
            "This rule can not have that value",
            error.errors()[0]["msg"],
        ) from None


def _rank(rule: Rule, kind: Kind, level: str | None) -> int:
    """How closely a rule fits this work. The closest one wins, and 0 means it does not fit."""
    if rule.applies_to == "all":
        return 1
    if rule.applies_to == kind:
        return 4 if kind == "proposal" else 2
    if rule.applies_to == LEVELS.get(level or ""):
        about_final = CATEGORY.get(rule.rule_key) in ABOUT_THE_FINAL_WORK
        return 0 if kind == "proposal" and about_final else 3
    return 0


def _fitting(rules: Iterable[Rule], kind: Kind, level: str | None) -> dict[str, Rule]:
    best: dict[str, tuple[int, Rule]] = {}
    for rule in rules:
        rank = _rank(rule, kind, level)
        if rank > best.get(rule.rule_key, (0, rule))[0]:
            best[rule.rule_key] = rank, rule
    return {key: rule for key, (_, rule) in best.items()}


def in_force(
    common: Iterable[Rule],
    school: Iterable[Rule],
    own: Iterable[OwnRule],
    kind: Kind,
    level: str | None,
) -> list[RuleShown]:
    """The common rules, then the school's over them, then the researcher's own over both."""
    out: dict[str, RuleShown] = {}
    packs: list[tuple[Source, Iterable[Rule]]] = [("common", common), ("school", school)]
    for source, pack in packs:
        for key, rule in _fitting(pack, kind, level).items():
            out[key] = RuleShown(
                key=key,
                category=rule.category,
                value=rule.value,
                source=source,
                source_url=rule.source_url,
                source_page=rule.source_page,
                source_words=rule.source_words,
                document_year=rule.document_year,
                checked_on=rule.checked_on,
                replaces=out.get(key),
            )
    for mine in sorted(own, key=lambda o: o.applies_to != "all"):
        if mine.applies_to in ("all", kind):
            under = out.get(mine.rule_key)
            out[mine.rule_key] = RuleShown(
                key=mine.rule_key,
                category=CATEGORY[mine.rule_key],
                value=mine.value,
                source="own",
                reason=mine.reason,
                replaces=under.replaces if under and under.source == "own" else under,
            )
    order = list(CATEGORY)
    return sorted(out.values(), key=lambda r: order.index(r.key))


def format_of(rules: Iterable[RuleShown]) -> FormatRules:
    return FormatRules.model_validate({r.key: r.value for r in rules if r.category == "format"})
