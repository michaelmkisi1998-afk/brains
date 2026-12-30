"""The statistical methods that BRAINS knows, what each one needs, and which one fits a question.

These are fixed rules and no AI, so that the same study always gets the same advice."""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Literal

Role = Literal["outcome", "exposure", "covariate", "group", "time", "event"]
Level = Literal["category", "order", "number"]
MEASURED: dict[str, Level] = {
    "nominal": "category",
    "ordinal": "order",
    "interval": "number",
    "ratio": "number",
}
ANY: frozenset[Level] = frozenset({"category", "order", "number"})
SORTED: frozenset[Level] = frozenset({"category", "order"})
NUMBER: frozenset[Level] = frozenset({"number"})
RANKED: frozenset[Level] = frozenset({"order", "number"})


@dataclass(frozen=True)
class Needs:
    role: Role
    levels: frozenset[Level]
    least: int = 1
    most: int = 1


@dataclass(frozen=True)
class Method:
    name: str
    does: str
    needs: tuple[Needs, ...]
    assumes: tuple[str, ...] = ()
    backup: str | None = None
    groups: tuple[int, int] | None = None
    """How many groups it can compare."""


MANY = 30
_apart = "Each person is counted once, and no two people are linked"
_even = "The values in each group are roughly bell-shaped, or each group is large"
_spread = "The values differ about as much in each group"
_outcome = Needs("outcome", SORTED)
_more = Needs("covariate", ANY, 0, MANY)

METHODS: dict[str, Method] = {
    "frequencies": Method(
        "Frequencies and percentages",
        "Counts how many people are in each category",
        (Needs("outcome", SORTED, 1, MANY),),
    ),
    "summary": Method(
        "Mean or median, with the spread",
        "Describes a number, such as age or weight",
        (Needs("outcome", RANKED, 1, MANY),),
        ("Use the mean if the values are roughly bell-shaped, and the median if they are not",),
    ),
    "prevalence": Method(
        "Prevalence with a 95% confidence interval",
        "Measures how common something is",
        (_outcome,),
        ("The sample stands for the population",),
    ),
    "incidence": Method(
        "Incidence with a 95% confidence interval",
        "Measures how many new cases appear over a time",
        (Needs("event", SORTED), Needs("time", NUMBER)),
        ("Nobody had it at the start", "The time that each person was followed is known"),
    ),
    "cross_table": Method(
        "Cross-tabulation",
        "Shows two groupings side by side, without a test",
        (_outcome, Needs("exposure", SORTED)),
    ),
    "chi_square": Method(
        "Chi-square test",
        "Tests whether two groupings are linked",
        (_outcome, Needs("exposure", SORTED)),
        (_apart, "At least 80% of the expected counts are 5 or more, and none is below 1"),
        "fisher_exact",
    ),
    "fisher_exact": Method(
        "Fisher's exact test",
        "Tests whether two groupings are linked when the counts are small",
        (_outcome, Needs("exposure", SORTED)),
        (_apart,),
    ),
    "odds_ratio": Method(
        "Odds ratio with a 95% confidence interval",
        "Compares the odds of the outcome with and without the exposure",
        (_outcome, Needs("exposure", SORTED)),
        (_apart, "The outcome and the exposure each have two values"),
        "fisher_exact",
    ),
    "risk_ratio": Method(
        "Risk ratio with a 95% confidence interval",
        "Compares the risk of the outcome with and without the exposure",
        (_outcome, Needs("exposure", SORTED)),
        (_apart, "The outcome and the exposure each have two values", "People were followed"),
        "fisher_exact",
    ),
    "t_test": Method(
        "Independent t-test",
        "Compares an average in two separate groups",
        (Needs("outcome", NUMBER), Needs("group", SORTED)),
        (_apart, _even, _spread),
        "mann_whitney",
        (2, 2),
    ),
    "paired_t_test": Method(
        "Paired t-test",
        "Compares two measurements of the same people",
        (Needs("outcome", NUMBER, 2, 2),),
        ("The differences between the two measurements are roughly bell-shaped",),
        "wilcoxon",
    ),
    "anova": Method(
        "One-way ANOVA",
        "Compares an average in three or more groups",
        (Needs("outcome", NUMBER), Needs("group", SORTED)),
        (_apart, _even, _spread),
        "kruskal_wallis",
        (3, 50),
    ),
    "mann_whitney": Method(
        "Mann-Whitney U test",
        "Compares ranks in two separate groups",
        (Needs("outcome", RANKED), Needs("group", SORTED)),
        (_apart,),
        None,
        (2, 2),
    ),
    "wilcoxon": Method(
        "Wilcoxon signed-rank test",
        "Compares two measurements of the same people by their ranks",
        (Needs("outcome", RANKED, 2, 2),),
        ("The differences are about as wide on each side of the middle",),
    ),
    "kruskal_wallis": Method(
        "Kruskal-Wallis test",
        "Compares ranks in three or more groups",
        (Needs("outcome", RANKED), Needs("group", SORTED)),
        (_apart,),
        None,
        (3, 50),
    ),
    "pearson": Method(
        "Pearson correlation",
        "Measures how closely two numbers move together in a straight line",
        (Needs("outcome", NUMBER), Needs("exposure", NUMBER)),
        (_apart, "The link looks like a straight line", "No few extreme values decide it"),
        "spearman",
    ),
    "spearman": Method(
        "Spearman correlation",
        "Measures how closely two ranks move together",
        (Needs("outcome", RANKED), Needs("exposure", RANKED)),
        (_apart, "The link goes one way only, up or down"),
    ),
    "linear_regression": Method(
        "Linear regression",
        "Shows how a number changes with one or more factors",
        (Needs("outcome", NUMBER), Needs("exposure", ANY, 1, MANY), _more),
        (
            _apart,
            "The links look like straight lines",
            "What the model does not explain is roughly bell-shaped and equally spread",
            "The factors do not repeat each other",
        ),
    ),
    "logistic_regression": Method(
        "Binary logistic regression",
        "Shows how the odds of an outcome with two values change with one or more factors",
        (_outcome, Needs("exposure", ANY, 1, MANY), _more),
        (
            _apart,
            "The outcome has two values",
            "There are about 10 cases of the rarer outcome for each factor",
            "The factors do not repeat each other",
        ),
    ),
    "multinomial_regression": Method(
        "Multinomial logistic regression",
        "Shows how the odds of an outcome with three or more values change with the factors",
        (_outcome, Needs("exposure", ANY, 1, MANY), _more),
        (
            _apart,
            "The outcome has three or more values",
            "The factors do not repeat each other",
        ),
    ),
    "kaplan_meier": Method(
        "Kaplan-Meier curve",
        "Shows how many are still without the event as time goes on",
        (Needs("time", NUMBER), Needs("event", SORTED), Needs("group", SORTED, 0)),
        ("Leaving the study early has nothing to do with the event",),
    ),
    "log_rank": Method(
        "Log-rank test",
        "Compares the time until an event between groups",
        (Needs("time", NUMBER), Needs("event", SORTED), Needs("group", SORTED)),
        (
            "Leaving the study early has nothing to do with the event",
            "The curves of the groups do not cross",
        ),
    ),
    "cox_regression": Method(
        "Cox regression",
        "Shows how the time until an event changes with one or more factors",
        (
            Needs("time", NUMBER),
            Needs("event", SORTED),
            Needs("exposure", ANY, 1, MANY),
            _more,
        ),
        (
            "Leaving the study early has nothing to do with the event",
            "The effect of each factor stays the same over time",
        ),
        "log_rank",
    ),
    "cronbach_alpha": Method(
        "Cronbach's alpha",
        "Checks whether the questions of one scale agree with each other",
        (Needs("outcome", RANKED, 2, MANY),),
        ("All the questions measure the same thing and point the same way",),
    ),
    "thematic_analysis": Method(
        "Thematic analysis",
        "Finds the themes in what people said, for interviews and group talks",
        (Needs("outcome", ANY, 0, MANY), Needs("exposure", ANY, 0, MANY)),
    ),
}
QUALITATIVE = {"thematic_analysis"}


@dataclass(frozen=True)
class Used:
    name: str
    role: Role
    level: Level | None
    """Nothing if nobody has said yet how it is measured."""


ROLE_WORDS: dict[Role, str] = {
    "outcome": "outcome",
    "exposure": "factor to compare",
    "covariate": "other factor to allow for",
    "group": "group",
    "time": "time",
    "event": "event",
}
LEVEL_WORDS: dict[Level, str] = {
    "category": "categories",
    "order": "ordered categories",
    "number": "a number",
}


def wrong(method: str, used: Sequence[Used], groups: int | None = None) -> list[str]:
    """What stops this method from answering with these variables, in plain words."""
    how = METHODS[method]
    known = {need.role for need in how.needs}
    # Two names for the thing that is compared. A method that has only one of them takes both.
    same: dict[Role, Role] = {"group": "exposure", "exposure": "group"}
    used = [
        replace(u, role=same[u.role])
        if u.role in same and u.role not in known and same[u.role] in known
        else u
        for u in used
    ]
    out: list[str] = []
    for need in how.needs:
        here = [u for u in used if u.role == need.role]
        word = ROLE_WORDS[need.role]
        if len(here) < need.least:
            more = f"{need.least} of them" if need.least > 1 else "one"
            out.append(f"{how.name} needs a variable as the {word}: choose {more}.")
        elif len(here) > need.most:
            out.append(f"{how.name} takes at most {need.most} as the {word}, not {len(here)}.")
        for one in here:
            if one.level is None:
                out.append(f'Say how "{one.name}" is measured.')
            elif one.level not in need.levels:
                wanted = " or ".join(LEVEL_WORDS[x] for x in LEVEL_WORDS if x in need.levels)
                out.append(
                    f'"{one.name}" is {LEVEL_WORDS[one.level]}, but {how.name} needs {wanted} '
                    f"as the {word}."
                )
    for one in used:
        if one.role not in known:
            out.append(f'{how.name} does not use a {ROLE_WORDS[one.role]}, such as "{one.name}".')
    if how.groups and groups is not None and not how.groups[0] <= groups <= how.groups[1]:
        few, many = how.groups
        span = f"{few} groups" if few == many else f"{few} or more groups"
        out.append(f"{how.name} compares {span}, not {groups}.")
    return list(dict.fromkeys(out))


@dataclass(frozen=True)
class Advice:
    method: str
    why: str


def advise(used: Sequence[Used], groups: int | None = None) -> Advice | None:
    """The usual first choice. Nothing if the variables do not say enough."""
    levels = {role: [u.level for u in used if u.role == role] for role in ROLE_WORDS}
    if any(None in found for found in levels.values()):
        return None
    outcome = levels["outcome"][0] if levels["outcome"] else None
    factors = [*levels["exposure"], *levels["group"]]
    others = levels["covariate"]
    if levels["time"] and levels["event"]:
        if others or levels["exposure"]:
            return Advice("cox_regression", "You follow people until an event, with factors.")
        if levels["group"]:
            return Advice("log_rank", "You compare the time until an event between groups.")
        return Advice("kaplan_meier", "You follow people until an event, in one group.")
    if outcome is None:
        return None
    if not factors and not others:
        if outcome == "number":
            return Advice("summary", "The outcome is a number, and nothing is compared.")
        return Advice("prevalence", "The outcome is a category, and nothing is compared.")
    if others or len(factors) > 1:
        if outcome == "number":
            return Advice("linear_regression", "The outcome is a number, with several factors.")
        if outcome == "category" and groups != 2 and groups is not None:
            return Advice(
                "multinomial_regression", "The outcome has several categories, and several factors."
            )
        return Advice("logistic_regression", "The outcome is a category, with several factors.")
    factor = factors[0]
    if factor == "number":
        if outcome == "number":
            return Advice("pearson", "Both the outcome and the factor are numbers.")
        if outcome == "order":
            return Advice("spearman", "The outcome is in ordered categories.")
        return Advice("logistic_regression", "The outcome is a category and the factor a number.")
    if outcome == "category":
        return Advice("chi_square", "Both the outcome and the factor are categories.")
    if groups is None:
        return None
    if outcome == "number":
        if groups == 2:
            return Advice("t_test", "You compare a number between two groups.")
        return Advice("anova", f"You compare a number between {groups} groups.")
    if groups == 2:
        return Advice("mann_whitney", "You compare ordered categories between two groups.")
    return Advice("kruskal_wallis", f"You compare ordered categories between {groups} groups.")
