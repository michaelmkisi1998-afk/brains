"""Worked examples. Published ones have their source beside them, read on 29 December 2026:

OPENEPI  Sullivan KM. Sample Size for a Proportion. https://www.openepi.com/PDFDocs/SSProporDoc.pdf
STATA    Power, precision, and sample size manual, https://www.stata.com/manuals/ and then
         pss-2powertwoproportions.pdf, pss-2powertwomeans.pdf or pss-2powerlogrank.pdf
R        power.prop.test, https://stat.ethz.ch/R-manual/R-devel/library/stats/html/power.prop.test.html
KILLIP   Killip S, et al. Ann Fam Med. 2004;2(3):204-8. https://pmc.ncbi.nlm.nih.gov/articles/PMC1466680/

HAND means worked out on paper with z = 1.959964 for 95% and 0.841621 for a power of 80%."""

import math
from collections.abc import Callable
from typing import Any

import pytest

from core.problems import Problem
from modules.analysis import sample_size as ss
from modules.analysis.working import NO_ADJUSTMENT, Adjust, Calculation, Work

USUAL: dict[str, Any] = {"confidence": 0.95, "power": 0.8}


def groups(made: Calculation) -> list[int]:
    return [g.people for g in made.groups]


def step(made: Calculation, what: str) -> float:
    return next(s.result for s in made.steps if s.what == what)


def survey(adjust: Adjust = NO_ADJUSTMENT, expected: float = 0.5, margin: float = 0.05) -> int:
    made = ss.one_proportion(expected=expected, margin=margin, confidence=0.95, adjust=adjust)
    return made.total


def test_one_proportion() -> None:
    # OPENEPI, page 1 to 2: 50%, 5% either way, one million people: 384.
    assert survey(Adjust(population=1_000_000)) == 384
    # HAND: 1.959964^2 x 0.25 / 0.0025 = 384.146, so 385 when there is no limit to the population.
    assert survey() == 385
    # HAND: 3.841459 x 0.25 / 0.01 = 96.036
    assert survey(margin=0.1) == 97
    # HAND: 3.841459 x 0.2 x 0.8 / 0.0025 = 245.853
    assert survey(expected=0.2) == 246


def test_each_adjustment() -> None:
    # HAND: 384.146 / (1 + 383.146 / 2000) = 322.39
    assert survey(Adjust(population=2000)) == 323
    # HAND: 96.0365 x 1.5 = 144.055
    assert survey(Adjust(design_effect=1.5), margin=0.1) == 145
    # HAND: 96.0365 / 0.9 = 106.707
    assert survey(Adjust(non_response=0.1), margin=0.1) == 107
    # HAND: 384.146 / 1.383146 = 277.733, then x 2 = 555.466, then / 0.9 = 617.184. Rounding at
    # each step would have given 620.
    assert survey(Adjust(population=1000, design_effect=2, non_response=0.1)) == 618


def test_the_design_effect_from_clusters() -> None:
    # KILLIP: 32 patients for each physician and a coefficient of 0.017 give 1.527.
    made = ss.one_proportion(
        expected=0.5,
        margin=0.1,
        confidence=0.95,
        adjust=Adjust(cluster_size=32, cluster_likeness=0.017),
    )
    assert step(made, "design effect") == pytest.approx(1.527)
    assert made.total == 147  # HAND: 96.0365 x 1.527 = 146.648
    assert survey(Adjust(cluster_size=1, cluster_likeness=0.3), margin=0.1) == 97


def test_one_mean() -> None:
    # HAND: (1.959964 x 10 / 2)^2 = 96.036
    assert ss.one_mean(deviation=10, margin=2, confidence=0.95).total == 97


def test_two_proportions() -> None:
    # STATA, example 1: 635 in each group, 1,270 together.
    made = ss.two_proportions(first=0.015, second=0.001, **USUAL)
    assert (groups(made), made.total) == ([635, 635], 1270)
    # HAND: together 0.0056667, then
    # (1.959964 x 0.0919338 + 0.841621 x 0.123590)^2 / 0.014^2 = 412.10
    # STATA, example 5, has 412 and 824. It solves the power equation itself, which also counts the
    # tiny chance of a difference the wrong way round, and there 412 is just enough (0.80001).
    made = ss.two_proportions(first=0.015, second=0.001, ratio=2, **USUAL)
    assert step(made, "people needed: the first group") == pytest.approx(412.10, abs=0.01)
    assert groups(made) == [413, 825]
    # R, examples: n = 76.7
    made = ss.two_proportions(first=0.5, second=0.75, confidence=0.95, power=0.9)
    assert step(made, "people needed: the first group") == pytest.approx(76.7, abs=0.05)
    assert groups(made) == [77, 77]


def test_two_means() -> None:
    # HAND: (1.959964 + 0.841621)^2 = 7.848879, x 2 / 0.09 = 174.42. STATA, example 1, has 176 in
    # each group, because it uses the t curve.
    made = ss.two_means(difference=0.3, first_deviation=1, second_deviation=1, **USUAL)
    assert groups(made) == [175, 175]
    # HAND: 7.848879 x (0.64 + 0.49) / 0.09 = 98.547. STATA, example 2, has 100 with the t curve.
    made = ss.two_means(difference=-0.3, first_deviation=0.8, second_deviation=0.7, **USUAL)
    assert groups(made) == [99, 99]
    # HAND: 7.848879 x (0.64 + 0.49 / 2) / 0.09 = 77.181, and twice that is 154.361
    made = ss.two_means(difference=0.3, first_deviation=0.8, second_deviation=0.7, ratio=2, **USUAL)
    assert groups(made) == [78, 155]


def test_case_control() -> None:
    # STATA, two proportions, example 2: 0.015 and an odds ratio of 0.0657 give 635 in each group.
    made = ss.case_control(exposed_controls=0.015, odds_ratio=0.0657, **USUAL)
    assert groups(made) == [635, 635]
    # HAND: cases 0.6 / 1.3 = 0.461538, together 0.380769, then
    # (1.959964 x 0.686704 + 0.841621 x 0.677142)^2 / 0.161538^2 = 3.670336 / 0.0260947 = 140.65
    made = ss.case_control(exposed_controls=0.3, odds_ratio=2, **USUAL)
    assert step(made, "exposed part of the cases") == pytest.approx(0.461538, abs=1e-6)
    assert groups(made) == [141, 141]


def test_cohort() -> None:
    # STATA, two proportions, example 1: 0.001 is a fifteenth of 0.015.
    made = ss.cohort(risk_unexposed=0.015, risk_ratio=1 / 15, **USUAL)
    assert groups(made) == [635, 635]


def test_survival() -> None:
    # STATA, log-rank test, example 2: a hazard ratio of 0.5 needs 66 events, 33 in each group.
    made = ss.survival(hazard_ratio=0.5, event_part=1, **USUAL)
    assert (made.events, groups(made)) == (66, [33, 33])
    # STATA, example 5: survival of 0.5 and 0.6 needs 266 events and 295 in each group. Its test is
    # one-sided at 5%, which has the z of 90% confidence on both sides.
    hazard = math.log(0.6) / math.log(0.5)
    made = ss.survival(hazard_ratio=hazard, event_part=0.45, confidence=0.9, power=0.8)
    assert (made.events, groups(made)) == (266, [295, 295])


def test_everything_that_went_in_comes_back_for_a_reason_and_a_source() -> None:
    made = ss.one_proportion(
        expected=0.2, margin=0.05, confidence=0.95, adjust=Adjust(2000, 1.5, non_response=0.1)
    )
    given = {i.name: i.value for i in made.inputs}
    assert given == {
        "confidence level": 0.95,
        "expected proportion": 0.2,
        "margin of error": 0.05,
        "population": 2000,
        "design effect": 1.5,
        "non-response": 0.1,
    }
    assert all(i.reason == i.source == "" and i.meaning for i in made.inputs)
    assert {i.name for i in made.inputs if i.expected} == {
        "expected proportion",
        "design effect",
        "non-response",
    }
    assert "margin of error squared" in made.formula
    assert all(s.working for s in made.steps)


def test_a_whole_number_is_not_rounded_up_by_the_computer() -> None:
    work = Work("one_mean", "")
    assert work.finish([("everybody", 90)], Adjust(non_response=0.1)).total == 100


def test_small_numbers_carry_a_caution() -> None:
    assert ss.two_proportions(first=0.015, second=0.001, **USUAL).cautions
    assert ss.two_proportions(first=0.4, second=0.6, **USUAL).cautions == []


OK: dict[str, Any] = {"expected": 0.5, "margin": 0.05, "confidence": 0.95}
TWO: dict[str, Any] = {"first": 0.2, "second": 0.4, **USUAL}


@pytest.mark.parametrize(
    ("made", "given", "says"),
    [
        (ss.one_proportion, OK | {"expected": 50}, "above 0 and below 1"),
        (ss.one_proportion, OK | {"expected": 0}, "above 0"),
        (ss.one_proportion, OK | {"expected": math.nan}, "above 0"),
        (ss.one_proportion, OK | {"expected": True}, "above 0"),
        (ss.one_proportion, OK | {"margin": 0}, "margin"),
        (ss.one_proportion, OK | {"margin": -0.05}, "margin"),
        (ss.one_proportion, OK | {"expected": 0.02}, "below 0 or above 1"),
        (ss.one_proportion, OK | {"confidence": 95}, "confidence"),
        (ss.one_proportion, OK | {"confidence": 0.05}, "confidence"),
        (ss.one_proportion, OK | {"margin": 1e-9}, "more than 10,000,000"),
        (ss.one_proportion, OK | {"adjust": Adjust(population=0)}, "population"),
        (ss.one_proportion, OK | {"adjust": Adjust(non_response=1)}, "non-response"),
        (ss.one_proportion, OK | {"adjust": Adjust(non_response=-0.1)}, "non-response"),
        (ss.one_proportion, OK | {"adjust": Adjust(design_effect=0.5)}, "design effect"),
        (ss.one_proportion, OK | {"adjust": Adjust(cluster_size=20)}, "go together"),
        (ss.one_proportion, OK | {"adjust": Adjust(None, 2, 20, 0.1)}, "not both"),
        (ss.one_proportion, OK | {"adjust": Adjust(300, 3)}, "only 300"),
        (ss.one_mean, {"deviation": 0, "margin": 1, "confidence": 0.95}, "deviation"),
        (ss.one_mean, {"deviation": math.inf, "margin": 1, "confidence": 0.95}, "deviation"),
        (ss.two_proportions, TWO | {"second": 0.2}, "nothing to find"),
        (ss.two_proportions, TWO | {"power": 0.2}, "power"),
        (ss.two_proportions, TWO | {"ratio": 0}, "ratio"),
        (ss.two_proportions, TWO | {"adjust": Adjust(population=500)}, "comparing groups"),
        (
            ss.two_means,
            {"difference": 0, "first_deviation": 1, "second_deviation": 1, **USUAL},
            "other than 0",
        ),
        (ss.case_control, {"exposed_controls": 0.3, "odds_ratio": 1, **USUAL}, "no difference"),
        (ss.case_control, {"exposed_controls": 0.3, "odds_ratio": -2, **USUAL}, "odds ratio"),
        (ss.cohort, {"risk_unexposed": 0.6, "risk_ratio": 2, **USUAL}, "no risk can be"),
        (ss.survival, {"hazard_ratio": 1, "event_part": 0.5, **USUAL}, "no difference"),
        (ss.survival, {"hazard_ratio": 2, "event_part": 0, **USUAL}, "event"),
    ],
)
def test_what_cannot_be_is_refused_in_plain_words(
    made: Callable[..., Calculation], given: dict[str, Any], says: str
) -> None:
    with pytest.raises(Problem) as refused:
        made(**given)
    assert refused.value.status == 422
    assert says in refused.value.detail


def test_saturation_is_guidance_with_a_real_source() -> None:
    # The summary of the review: "a narrow range of interviews (9-17) or focus group discussions
    # (4-8)".
    assert [(s.kind, s.least, s.most) for s in ss.SATURATION] == [
        ("interviews", 9, 17),
        ("focus_groups", 4, 8),
    ]
