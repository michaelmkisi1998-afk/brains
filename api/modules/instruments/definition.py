"""The shape of a form: exactly what form_rules.look() reads, and the words people see.

A field with nothing in it is left out, so that what is served, what is checked and what the
checksum covers are the same JSON.
"""

from collections.abc import Mapping
from typing import Annotated, Any, Literal, cast

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Discriminator,
    Field,
    StrictBool,
    StrictFloat,
    StrictInt,
    StrictStr,
    StringConstraints,
    Tag,
    model_validator,
)

DEEPEST = 6
MOST_SECTIONS, MOST_QUESTIONS, MOST_OPTIONS, MOST_OPTIONS_IN_ALL = 60, 500, 300, 5_000
QuestionType = Literal[
    "short_text",
    "long_text",
    "integer",
    "decimal",
    "date",
    "time",
    "single_select",
    "multiple_select",
    "yes_no",
    "rating",
    "location",
    "image",
    "audio",
    "file",
    "consent",
    "calculated",
    "repeat_group",
]


def _plain(value: Any) -> Any:
    """5.0 is saved as 5, because a phone writes it so and the checksum must be the same."""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, int | float) and not abs(value) <= 10**30:  # Also refuses NaN.
        raise ValueError("This number is too big")
    if isinstance(value, str) and len(value) > 500:
        raise ValueError("This is too long")
    return value


def _not_yes_or_no(value: Any) -> Any:
    if isinstance(value, bool):
        raise ValueError("This must be a number, a date or a time")
    return value


def _shallow(rule: Any) -> Any:
    """Before anything else reads it, so that no depth can hurt."""
    waiting = [(rule, 1)]
    while waiting:
        one, depth = waiting.pop()
        if isinstance(one, Mapping):
            if depth > DEEPEST:
                raise ValueError("This rule has too many steps inside each other")
            waiting += [(v, depth + 1) for v in one.values()]  # pyright: ignore[reportUnknownVariableType]
        elif isinstance(one, list):
            waiting += [(v, depth) for v in one]  # pyright: ignore[reportUnknownVariableType]
    return rule


def _by_name(value: Any) -> str | None:
    """Every rule and every sum has one name that says which kind it is."""
    names: Any = getattr(value, "__pydantic_fields__", value)
    if not isinstance(names, dict):
        return None
    found = next((n for n in cast("dict[str, Any]", names) if n in _NAMES), None)
    return "not" if found == "opposite" else found


Number = Annotated[StrictInt | StrictFloat, BeforeValidator(_plain)]
"""Wider than a phone can hold. The checks say so in words, before the form is published."""
Limit = Annotated[
    StrictInt | StrictFloat | StrictStr, BeforeValidator(_plain), BeforeValidator(_not_yes_or_no)
]
Value = Annotated[StrictBool | StrictInt | StrictFloat | StrictStr, BeforeValidator(_plain)]
Named = Annotated[StrictStr, StringConstraints(max_length=100)]
Language = Annotated[str, StringConstraints(pattern=r"^[a-z]{2,3}$")]
Line = Annotated[str, StringConstraints(max_length=500)]
Label = Annotated[str, StringConstraints(max_length=2_000)]
LongText = Annotated[str, StringConstraints(max_length=20_000)]
Titles = Annotated[dict[Language, Line], Field(max_length=10)]
Words = Annotated[dict[Language, Label], Field(max_length=10)]


class Part(BaseModel):
    # The same for what comes in and what goes out, so the web has one type for both.
    model_config = ConfigDict(extra="forbid", json_schema_mode_override="validation")


def _nothing(value: Any) -> bool:
    return value is None or value is False or value == [] or value == {}


def _no_default(schema: dict[str, Any]) -> None:
    """The web must know that a field with nothing in it is left out."""
    schema.pop("default", None)


# When something is asked


How = Literal[
    "answered",
    "not_answered",
    "equals",
    "not_equals",
    "includes",
    "above",
    "at_least",
    "below",
    "at_most",
]


class WhenAll(Part):
    all: Annotated[list["Rule"], Field(min_length=1, max_length=50)]


class WhenAny(Part):
    any: Annotated[list["Rule"], Field(min_length=1, max_length=50)]


class WhenNot(Part):
    opposite: "Rule" = Field(alias="not")


class WhenAnswer(Part):
    question: Named
    how: How = Field(alias="is")
    value: Value | None = Field(
        default=None, exclude_if=lambda v: v is None, json_schema_extra=_no_default
    )


Rule = Annotated[
    Annotated[WhenAll, Tag("all")]
    | Annotated[WhenAny, Tag("any")]
    | Annotated[WhenNot, Tag("not")]
    | Annotated[WhenAnswer, Tag("question")],
    Discriminator(_by_name),
]


# What is worked out


Several = Annotated[list["Sum"], Field(min_length=1, max_length=50)]


class SumNumber(Part):
    number: Number


class SumToday(Part):
    today: Literal[True]


class SumAnswer(Part):
    answer: Named


class SumCount(Part):
    count_of: Named


class SumRows(Part):
    sum_of: tuple[Named, Named]
    """The group, and the question inside it."""


class SumRound(Part):
    round: tuple["Sum", Annotated[StrictInt, Field(ge=-1_000, le=1_000)]]


class SumYears(Part):
    years_between: tuple["Sum", "Sum"]


class SumAdd(Part):
    add: Several


class SumSubtract(Part):
    subtract: Several


class SumMultiply(Part):
    multiply: Several


class SumDivide(Part):
    divide: Several


Sum = Annotated[
    Annotated[SumNumber, Tag("number")]
    | Annotated[SumToday, Tag("today")]
    | Annotated[SumAnswer, Tag("answer")]
    | Annotated[SumCount, Tag("count_of")]
    | Annotated[SumRows, Tag("sum_of")]
    | Annotated[SumRound, Tag("round")]
    | Annotated[SumYears, Tag("years_between")]
    | Annotated[SumAdd, Tag("add")]
    | Annotated[SumSubtract, Tag("subtract")]
    | Annotated[SumMultiply, Tag("multiply")]
    | Annotated[SumDivide, Tag("divide")],
    Discriminator(_by_name),
]
_NAMES = {
    *("all", "any", "not", "opposite", "question", "number", "today", "answer", "count_of"),
    *("sum_of", "round", "years_between", "add", "subtract", "multiply", "divide"),
}


# The form


class Limits(Part):
    min: Limit | None = Field(
        default=None, exclude_if=lambda v: v is None, json_schema_extra=_no_default
    )
    """A number, a date or a time. For choices and groups: how many."""
    max: Limit | None = Field(
        default=None, exclude_if=lambda v: v is None, json_schema_extra=_no_default
    )
    not_future: bool = Field(default=False, exclude_if=_nothing, json_schema_extra=_no_default)
    min_length: int | None = Field(
        default=None,
        ge=0,
        le=100_000,
        exclude_if=lambda v: v is None,
        json_schema_extra=_no_default,
    )
    max_length: int | None = Field(
        default=None,
        ge=0,
        le=100_000,
        exclude_if=lambda v: v is None,
        json_schema_extra=_no_default,
    )
    format: Literal["digits", "letters_digits", "phone"] | None = Field(
        default=None, exclude_if=_nothing, json_schema_extra=_no_default
    )


class FormOption(Part):
    value: Annotated[str, StringConstraints(max_length=100)]
    label: Titles = {}


class FormQuestionText(Part):
    key: Named
    type: QuestionType
    label: Words = {}
    hint: Words | None = Field(default=None, exclude_if=_nothing, json_schema_extra=_no_default)
    required: bool = Field(default=False, exclude_if=_nothing, json_schema_extra=_no_default)
    constraints: Limits | None = Field(
        default=None, exclude_if=lambda v: v is None or v == Limits(), json_schema_extra=_no_default
    )
    relevance: Annotated[Rule, BeforeValidator(_shallow)] | None = Field(
        default=None, exclude_if=_nothing, json_schema_extra=_no_default
    )
    calculation: Annotated[Sum, BeforeValidator(_shallow)] | None = Field(
        default=None, exclude_if=_nothing, json_schema_extra=_no_default
    )
    options: list[FormOption] = Field(
        default=[], max_length=MOST_OPTIONS, exclude_if=_nothing, json_schema_extra=_no_default
    )
    questions: list["FormQuestionText"] = Field(
        default=[], max_length=MOST_QUESTIONS, exclude_if=_nothing, json_schema_extra=_no_default
    )
    """Only for a repeat group: what is asked for each one."""
    identifier: bool = Field(default=False, exclude_if=_nothing, json_schema_extra=_no_default)
    """Such as a name or a phone number. The answer is stored apart and encrypted."""


class FormSectionText(Part):
    title: Titles = {}
    relevance: Annotated[Rule, BeforeValidator(_shallow)] | None = Field(
        default=None, exclude_if=_nothing, json_schema_extra=_no_default
    )
    questions: list[FormQuestionText] = Field(default=[], max_length=MOST_QUESTIONS)


class FormDefinition(Part):
    languages: list[Language] = Field(default=["en"], min_length=1, max_length=5)
    requires_consent: bool = Field(
        default=False, exclude_if=_nothing, json_schema_extra=_no_default
    )
    consent_text: Annotated[dict[Language, LongText], Field(max_length=10)] | None = Field(
        default=None, exclude_if=_nothing, json_schema_extra=_no_default
    )
    gps_enabled: bool = Field(default=False, exclude_if=_nothing, json_schema_extra=_no_default)
    sections: list[FormSectionText] = Field(default=[], max_length=MOST_SECTIONS)

    @model_validator(mode="after")
    def _not_too_big(self) -> "FormDefinition":
        if len(set(self.languages)) < len(self.languages):
            raise ValueError("A language is there twice")
        waiting = [(q, 1) for s in self.sections for q in s.questions]
        questions = options = 0
        while waiting:
            one, depth = waiting.pop()
            questions, options = questions + 1, options + len(one.options)
            if questions > MOST_QUESTIONS or options > MOST_OPTIONS_IN_ALL or depth > 3:
                raise ValueError("This form is too big")
            waiting += [(q, depth + 1) for q in one.questions]
        return self

    def as_json(self) -> dict[str, Any]:
        return self.model_dump(mode="json", by_alias=True)
