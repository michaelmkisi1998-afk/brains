"""What every sample size calculation shares: its inputs, its steps, the corrections at the end, and
the refusals."""

import math
from dataclasses import dataclass
from statistics import NormalDist
from typing import Literal

from pydantic import BaseModel

from core.problems import Problem

Method = Literal[
    "one_proportion",
    "one_mean",
    "two_proportions",
    "two_means",
    "case_control",
    "cohort",
    "survival",
]
MOST_PEOPLE = 10_000_000
TINY = 1e-9
"""Computers write 100 as 100.00000000000001 at times, and that is not a reason for one more."""


class Input(BaseModel):
    name: str
    meaning: str
    value: float
    expected: bool = False
    """A guess about the result, which needs a source: an earlier study or a pilot."""
    reason: str = ""
    """Both are for the researcher to fill in."""
    source: str = ""


class Step(BaseModel):
    what: str
    working: str
    result: float


class Group(BaseModel):
    name: str
    people: int


class Calculation(BaseModel):
    method: Method
    formula: str
    """In words."""
    inputs: list[Input]
    steps: list[Step]
    groups: list[Group]
    total: int
    """To invite. With people who may not answer already added."""
    events: int | None = None
    """For survival studies: how many events, such as deaths, the study has to see."""
    cautions: list[str]


@dataclass(frozen=True)
class Adjust:
    """What the plan of the study adds to the number. Give the design effect itself, or the people
    in each cluster and how alike they are, but not both. The correction for a small
    population comes before the design effect, as in OpenEpi's formula for surveys."""

    population: int | None = None
    """Only to describe one population, not to compare groups."""
    design_effect: float | None = None
    cluster_size: float | None = None
    cluster_likeness: float | None = None
    """The intracluster correlation coefficient."""
    non_response: float = 0


def refuse(detail: str, action: str = "") -> Problem:
    return Problem(422, "impossible_input", "This cannot be calculated", detail, action)


def number(value: float, name: str, low: float, high: float, hint: str = "") -> float:
    """Between the two, and neither of them."""
    if isinstance(value, bool) or not math.isfinite(value) or not low < value < high:
        top = "" if high == math.inf else f" and below {high:g}"
        raise refuse(f"The {name} must be above {low:g}{top}.", hint)
    return float(value)


def share(value: float, name: str) -> float:
    return number(value, name, 0, 1, "Write a percentage as a part of 1, so 25% is 0.25.")


def _z_confidence(confidence: float) -> float:
    if not 0.5 <= share(confidence, "confidence level") <= 0.9999:
        raise refuse("The confidence level must be from 0.5 to 0.9999.", "Most studies use 0.95.")
    return NormalDist().inv_cdf(1 - (1 - confidence) / 2)


def _z_power(power: float) -> float:
    if not 0.5 <= share(power, "power") <= 0.9999:
        raise refuse("The power must be from 0.5 to 0.9999.", "Most studies use 0.8 or 0.9.")
    return NormalDist().inv_cdf(power)


CONFIDENCE = "How sure you want to be that the result is not only chance"
POWER = "The chance of finding the difference if it is really there"


class Work:
    """Collects the inputs and the steps in the order in which a reader follows them."""

    def __init__(self, method: Method, formula: str) -> None:
        self.method: Method = method
        self.formula = formula
        self.inputs: list[Input] = []
        self.steps: list[Step] = []
        self.cautions: list[str] = []
        self.events: int | None = None

    def given(self, name: str, value: float, meaning: str, expected: bool = False) -> None:
        self.inputs.append(Input(name=name, value=value, meaning=meaning, expected=expected))

    def step(self, what: str, working: str, result: float) -> float:
        if not math.isfinite(result) or result > MOST_PEOPLE:
            raise refuse(
                f"This would need more than {MOST_PEOPLE:,} people.",
                "The difference or the margin is too small to study. Choose a larger one.",
            )
        self.steps.append(Step(what=what, working=working, result=result))
        return result

    def curve(self, confidence: float, power: float | None = None) -> tuple[float, float]:
        z = _z_confidence(confidence)
        self.given("confidence level", confidence, CONFIDENCE)
        self.step("z for the confidence level", f"for {confidence:g}, on both sides", z)
        if power is None:
            return z, 0
        zb = _z_power(power)
        self.given("power", power, POWER)
        self.step("z for the power", f"for {power:g}", zb)
        return z, zb

    def finish(self, groups: list[tuple[str, float]], adjust: Adjust) -> Calculation:
        people = adjust.population
        if people is not None:
            if len(groups) > 1:
                raise refuse(
                    "The correction for a small population is only for describing one population, "
                    "not for comparing groups.",
                    "Leave the population size out.",
                )
            if isinstance(people, bool) or people != int(people) or people < 2:
                raise refuse("The population must be a whole number of 2 or more.")
            self.given("population", people, "Everybody that the study is about")
            name, n = groups[0]
            smaller = self.step(
                "correct for a small population",
                f"n / (1 + (n - 1) / population) = {n:.4g} / (1 + ({n:.4g} - 1) / {people})",
                n / (1 + (n - 1) / people),
            )
            groups = [(name, smaller)]
        effect = self._design_effect(adjust)
        if effect != 1:
            groups = [
                (name, self.step(f"clusters: {name}", f"{n:.6g} x {effect:.6g}", n * effect))
                for name, n in groups
            ]
        silent = adjust.non_response
        if silent != 0:
            number(silent, "non-response", 0, 0.9, "Write 10% as 0.1.")
            self.given("non-response", silent, "The part of the people who may not answer", True)
            groups = [
                (
                    name,
                    self.step(
                        f"people who may not answer: {name}",
                        f"{n:.6g} / (1 - {silent:g})",
                        n / (1 - silent),
                    ),
                )
                for name, n in groups
            ]
        made = [Group(name=name, people=max(math.ceil(n - TINY), 1)) for name, n in groups]
        total = sum(g.people for g in made)
        if people is not None and total > people:
            raise refuse(
                f"The study would need {total:,} people, but there are only {people:,}.",
                "Ask everybody instead of a sample, or accept a wider margin of error.",
            )
        return Calculation(
            method=self.method,
            formula=self.formula,
            inputs=self.inputs,
            steps=self.steps,
            groups=made,
            total=total,
            events=self.events,
            cautions=self.cautions,
        )

    def _design_effect(self, adjust: Adjust) -> float:
        size, likeness = adjust.cluster_size, adjust.cluster_likeness
        if adjust.design_effect is not None:
            if size is not None or likeness is not None:
                raise refuse(
                    "Give the design effect, or the cluster size and the likeness, but not both."
                )
            if not 1 <= number(adjust.design_effect, "design effect", 0, 100) < 100:
                raise refuse("The design effect must be 1 or more.", "1 means no clusters.")
            meaning = "How many times more people are needed because they come in clusters"
            self.given("design effect", adjust.design_effect, meaning, True)
            return adjust.design_effect
        if size is None and likeness is None:
            return 1
        if size is None or likeness is None:
            raise refuse("The cluster size and the likeness inside a cluster go together.")
        if isinstance(size, bool) or not math.isfinite(size) or not 1 <= size <= 100_000:
            raise refuse("The cluster size must be from 1 to 100,000.")
        if likeness != 0:
            share(likeness, "likeness inside a cluster")
        self.given("cluster size", size, "People taken from each cluster, such as a village")
        meaning = "How alike people in one cluster are (the intracluster correlation coefficient)"
        self.given("likeness inside a cluster", likeness, meaning, True)
        return self.step(
            "design effect", f"1 + ({size:g} - 1) x {likeness:g}", 1 + (size - 1) * likeness
        )


NO_ADJUSTMENT = Adjust()
