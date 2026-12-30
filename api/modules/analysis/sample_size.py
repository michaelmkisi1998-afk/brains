"""How many people a study needs. Nothing is assumed in silence: every input is given back, so that
the researcher can add the reason for it and its source.

Rounding is done once, at the end, and upwards. The formulas use the normal curve, as the published
ones do. So a statistical program may differ by one or two people, for example because it uses the
t curve for means."""

import math
from typing import Literal

from pydantic import BaseModel

from modules.analysis.working import (
    NO_ADJUSTMENT,
    TINY,
    Adjust,
    Calculation,
    Work,
    number,
    refuse,
    share,
)


def one_proportion(
    *, expected: float, margin: float, confidence: float, adjust: Adjust = NO_ADJUSTMENT
) -> Calculation:
    """To measure how common something is, such as a prevalence."""
    p = share(expected, "expected proportion")
    d = share(margin, "margin of error")
    if d >= min(p, 1 - p):
        raise refuse(
            f"A margin of {d:g} around {p:g} would reach below 0 or above 1.",
            "Choose a margin smaller than the proportion itself. Half of it is common.",
        )
    work = Work(
        "one_proportion",
        "z squared, times the expected proportion, times one minus the expected proportion, "
        "divided by the margin of error squared",
    )
    z, _ = work.curve(confidence)
    work.given("expected proportion", p, "How common it probably is", True)
    work.given("margin of error", d, "How far the result may be from the truth, on each side")
    n = work.step(
        "people needed", f"{z:.4f}^2 x {p:g} x (1 - {p:g}) / {d:g}^2", z**2 * p * (1 - p) / d**2
    )
    _few(work, [("the group", n, p)])
    return work.finish([("everybody", n)], adjust)


def one_mean(
    *, deviation: float, margin: float, confidence: float, adjust: Adjust = NO_ADJUSTMENT
) -> Calculation:
    """To measure an average, such as a mean weight."""
    s = number(deviation, "standard deviation", 0, math.inf)
    d = number(margin, "margin of error", 0, math.inf)
    work = Work(
        "one_mean", "z times the standard deviation, divided by the margin of error, all squared"
    )
    z, _ = work.curve(confidence)
    work.given("standard deviation", s, "How much the values differ between people", True)
    work.given("margin of error", d, "How far the result may be from the truth, on each side")
    n = work.step("people needed", f"({z:.4f} x {s:g} / {d:g})^2", (z * s / d) ** 2)
    return work.finish([("everybody", n)], adjust)


TWO_PROPORTIONS = (
    "z for the confidence level times the spread if both groups were the same, plus z for the "
    "power times the spread as expected, all squared, divided by the squared difference between "
    "the two proportions"
)


def _compare(
    work: Work,
    names: tuple[str, str],
    p1: float,
    p2: float,
    ratio: float,
    curve: tuple[float, float],
    adjust: Adjust,
) -> Calculation:
    if abs(p1 - p2) < TINY:
        raise refuse("The two groups are expected to be the same, so there is nothing to find.")
    k = number(ratio, "ratio between the groups", 0, 1000)
    work.given("ratio", k, f"People in the group of {names[1]} for each one of {names[0]}")
    za, zb = curve
    mean = work.step(
        "both groups together",
        f"({p1:.6g} + {k:g} x {p2:.6g}) / (1 + {k:g})",
        (p1 + k * p2) / (1 + k),
    )
    same = za * math.sqrt((1 + 1 / k) * mean * (1 - mean))
    other = zb * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2) / k)
    n = work.step(
        f"people needed: {names[0]}",
        f"({za:.4f} x sqrt((1 + 1/{k:g}) x {mean:.6g} x {1 - mean:.6g}) + {zb:.4f} x "
        f"sqrt({p1:.6g} x {1 - p1:.6g} + {p2:.6g} x {1 - p2:.6g} / {k:g}))^2 / "
        f"({p1:.6g} - {p2:.6g})^2",
        ((same + other) / (p1 - p2)) ** 2,
    )
    second = work.step(f"people needed: {names[1]}", f"{n:.6g} x {k:g}", n * k)
    _few(work, [(names[0], n, p1), (names[1], second, p2)])
    return work.finish([(names[0], n), (names[1], second)], adjust)


def _few(work: Work, groups: list[tuple[str, float, float]]) -> None:
    for name, n, p in groups:
        if n * min(p, 1 - p) < 5:
            work.cautions.append(
                f"In {name}, fewer than 5 people are expected on one side. The formula is weak "
                "there, so ask a statistician about an exact method."
            )


def two_proportions(
    *,
    first: float,
    second: float,
    confidence: float,
    power: float,
    ratio: float = 1,
    adjust: Adjust = NO_ADJUSTMENT,
) -> Calculation:
    """To compare how common something is in two groups. `ratio` is second to first."""
    p1, p2 = share(first, "first proportion"), share(second, "second proportion")
    work = Work("two_proportions", TWO_PROPORTIONS)
    curve = work.curve(confidence, power)
    work.given("first proportion", p1, "How common it probably is in the first group", True)
    work.given("second proportion", p2, "How common it probably is in the second group", True)
    return _compare(work, ("the first group", "the second group"), p1, p2, ratio, curve, adjust)


def two_means(
    *,
    difference: float,
    first_deviation: float,
    second_deviation: float,
    confidence: float,
    power: float,
    ratio: float = 1,
    adjust: Adjust = NO_ADJUSTMENT,
) -> Calculation:
    """To compare an average in two groups. `ratio` is second to first."""
    if difference == 0 or isinstance(difference, bool) or not math.isfinite(difference):
        raise refuse("The difference between the two means must be a number other than 0.")
    s1 = number(first_deviation, "first standard deviation", 0, math.inf)
    s2 = number(second_deviation, "second standard deviation", 0, math.inf)
    k = number(ratio, "ratio between the groups", 0, 1000)
    work = Work(
        "two_means",
        "the two z values added and squared, times the first variance plus the second variance "
        "divided by the ratio, divided by the difference squared",
    )
    za, zb = work.curve(confidence, power)
    work.given("difference", difference, "The smallest difference that would matter", True)
    work.given("first standard deviation", s1, "How much people in the first group differ", True)
    work.given("second standard deviation", s2, "How much people in the second group differ", True)
    work.given("ratio", k, "People in the second group for each one in the first")
    n = work.step(
        "people needed: the first group",
        f"({za:.4f} + {zb:.4f})^2 x ({s1:g}^2 + {s2:g}^2 / {k:g}) / {difference:g}^2",
        (za + zb) ** 2 * (s1**2 + s2**2 / k) / difference**2,
    )
    second = work.step("people needed: the second group", f"{n:.6g} x {k:g}", n * k)
    return work.finish([("the first group", n), ("the second group", second)], adjust)


def _ratio_of(value: float, name: str) -> float:
    number(value, name, 0, math.inf)
    if abs(value - 1) < TINY:
        raise refuse(f"The {name} of 1 means no difference, so there is nothing to find.")
    return value


def case_control(
    *,
    exposed_controls: float,
    odds_ratio: float,
    confidence: float,
    power: float,
    controls_per_case: float = 1,
    adjust: Adjust = NO_ADJUSTMENT,
) -> Calculation:
    """To compare past exposure in people with an illness (cases) and without it (controls)."""
    p0 = share(exposed_controls, "exposed part of the controls")
    odds = _ratio_of(odds_ratio, "odds ratio")
    work = Work(
        "case_control",
        "The exposed part of the cases follows from the odds ratio. Then: " + TWO_PROPORTIONS,
    )
    curve = work.curve(confidence, power)
    work.given("exposed part of the controls", p0, "How common the exposure is without it", True)
    work.given("odds ratio", odds, "The smallest odds ratio that would matter", True)
    p1 = work.step(
        "exposed part of the cases",
        f"{odds:g} x {p0:g} / (1 + {p0:g} x ({odds:g} - 1))",
        odds * p0 / (1 + p0 * (odds - 1)),
    )
    return _compare(work, ("cases", "controls"), p1, p0, controls_per_case, curve, adjust)


def cohort(
    *,
    risk_unexposed: float,
    risk_ratio: float,
    confidence: float,
    power: float,
    unexposed_per_exposed: float = 1,
    adjust: Adjust = NO_ADJUSTMENT,
) -> Calculation:
    """To follow exposed and unexposed people and compare how many fall ill."""
    p0 = share(risk_unexposed, "risk without the exposure")
    times = _ratio_of(risk_ratio, "risk ratio")
    if p0 * times >= 1:
        raise refuse(
            f"A risk of {p0:g} times {times:g} is not below 1, and no risk can be that high.",
            "Lower the risk ratio or the risk without the exposure.",
        )
    work = Work(
        "cohort",
        "The risk with the exposure is the risk without it times the risk ratio. Then: "
        + TWO_PROPORTIONS,
    )
    curve = work.curve(confidence, power)
    work.given("risk without the exposure", p0, "The part who fall ill without it", True)
    work.given("risk ratio", times, "The smallest risk ratio that would matter", True)
    p1 = work.step("risk with the exposure", f"{p0:g} x {times:g}", p0 * times)
    names = ("exposed people", "unexposed people")
    return _compare(work, names, p1, p0, unexposed_per_exposed, curve, adjust)


def survival(
    *,
    hazard_ratio: float,
    event_part: float,
    confidence: float,
    power: float,
    ratio: float = 1,
    adjust: Adjust = NO_ADJUSTMENT,
) -> Calculation:
    """To compare the time until an event in two groups, by Schoenfeld's formula. `event_part` is
    the part of all people who have the event before the study ends, or 1 for everybody."""
    hazard = _ratio_of(hazard_ratio, "hazard ratio")
    part = 1.0 if event_part == 1 else share(event_part, "part of the people who have the event")
    k = number(ratio, "ratio between the groups", 0, 1000)
    work = Work(
        "survival",
        "Events needed: the two z values added and squared, divided by the part of people in the "
        "first group, by the part in the second group, and by the squared natural logarithm of "
        "the hazard ratio. People needed: the events divided by the part who have the event",
    )
    za, zb = work.curve(confidence, power)
    work.given("hazard ratio", hazard, "The smallest hazard ratio that would matter", True)
    work.given("part with the event", part, "The part who have it before the study ends", True)
    work.given("ratio", k, "People in the second group for each one in the first")
    one, two = 1 / (1 + k), k / (1 + k)
    events = work.step(
        "events needed",
        f"({za:.4f} + {zb:.4f})^2 / ({one:.4g} x {two:.4g} x ln({hazard:g})^2)",
        (za + zb) ** 2 / (one * two * math.log(hazard) ** 2),
    )
    work.events = math.ceil(events - TINY)
    n = work.step("people needed", f"{events:.6g} / {part:g}", events / part)
    first = work.step("people needed: the first group", f"{n:.6g} x {one:.4g}", n * one)
    second = work.step("people needed: the second group", f"{n:.6g} x {two:.4g}", n * two)
    return work.finish([("the first group", first), ("the second group", second)], adjust)


_ADVICE = (
    "These numbers come from studies of people who are much alike, with a narrow aim. Plan for "
    "more if yours differ, or for each group that you want to compare. Stop when new talks bring "
    "no new ideas, and write down how you saw that."
)
_REVIEW = (
    "Hennink, M., & Kaiser, B. N. (2022). Sample sizes for saturation in qualitative research: A "
    "systematic review of empirical tests. Social Science & Medicine, 292, 114523."
)


class Saturation(BaseModel):
    """What studies found, for interviews and group talks. It is guidance and not a formula."""

    kind: Literal["interviews", "focus_groups"]
    least: int
    most: int
    advice: str = _ADVICE
    source: str = _REVIEW
    doi: str = "10.1016/j.socscimed.2021.114523"


SATURATION = [
    Saturation(kind="interviews", least=9, most=17),
    Saturation(kind="focus_groups", least=4, most=8),
]
