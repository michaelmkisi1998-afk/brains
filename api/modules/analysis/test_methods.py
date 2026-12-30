import pytest

from modules.analysis.methods import METHODS, Used, advise, wrong


def used(*parts: tuple[str, str | None]) -> list[Used]:
    return [Used(f"{role} {i}", role, level) for i, (role, level) in enumerate(parts)]  # pyright: ignore[reportArgumentType]


@pytest.mark.parametrize(
    ("parts", "groups", "method"),
    [
        ([("outcome", "category")], None, "prevalence"),
        ([("outcome", "number")], None, "summary"),
        ([("outcome", "category"), ("exposure", "category")], None, "chi_square"),
        ([("outcome", "number"), ("group", "category")], 2, "t_test"),
        ([("outcome", "number"), ("group", "category")], 4, "anova"),
        ([("outcome", "order"), ("group", "category")], 2, "mann_whitney"),
        ([("outcome", "order"), ("group", "category")], 3, "kruskal_wallis"),
        ([("outcome", "number"), ("exposure", "number")], None, "pearson"),
        ([("outcome", "order"), ("exposure", "number")], None, "spearman"),
        ([("outcome", "category"), ("exposure", "number")], None, "logistic_regression"),
        (
            [("outcome", "category"), ("exposure", "category"), ("covariate", "number")],
            None,
            "logistic_regression",
        ),
        (
            [("outcome", "category"), ("exposure", "category"), ("covariate", "number")],
            3,
            "multinomial_regression",
        ),
        (
            [("outcome", "number"), ("exposure", "category"), ("covariate", "number")],
            None,
            "linear_regression",
        ),
        ([("time", "number"), ("event", "category")], None, "kaplan_meier"),
        ([("time", "number"), ("event", "category"), ("group", "category")], None, "log_rank"),
        (
            [("time", "number"), ("event", "category"), ("exposure", "number")],
            None,
            "cox_regression",
        ),
        ([("outcome", None)], None, None),
        ([("outcome", "number"), ("group", "category")], None, None),
        ([("exposure", "number")], None, None),
    ],
)
def test_the_usual_first_choice(
    parts: list[tuple[str, str | None]], groups: int | None, method: str | None
) -> None:
    found = advise(used(*parts), groups)
    assert (found.method if found else None) == method


@pytest.mark.parametrize(
    ("method", "parts", "groups", "part"),
    [
        ("t_test", [("outcome", "category"), ("group", "category")], 2, "needs a number"),
        ("t_test", [("outcome", "number"), ("group", "category")], 3, "compares 2 groups, not 3"),
        ("anova", [("outcome", "number"), ("group", "category")], 2, "3 or more groups, not 2"),
        ("t_test", [("outcome", "number")], 2, "needs a variable as the group"),
        ("chi_square", [("outcome", None), ("exposure", "category")], None, "is measured"),
        ("summary", [("outcome", "number"), ("time", "number")], None, "does not use a time"),
        ("t_test", [("outcome", "number")] * 2 + [("group", "category")], 2, "at most 1"),
    ],
)
def test_a_method_that_cannot_answer_says_why(
    method: str, parts: list[tuple[str, str | None]], groups: int | None, part: str
) -> None:
    assert any(part in line for line in wrong(method, used(*parts), groups))


def test_what_is_advised_can_always_be_used() -> None:
    levels = ("category", "order", "number")
    roles = ("exposure", "group", "covariate")
    for outcome in levels:
        for groups in (None, 2, 3):
            for role in roles:
                for level in levels:
                    parts = used(("outcome", outcome), (role, level))
                    if (found := advise(parts, groups)) and role != "covariate":
                        faults = wrong(found.method, parts, groups)
                        assert not [f for f in faults if "measured" in f or "needs" in f], (
                            found.method,
                            outcome,
                            role,
                            level,
                            faults,
                        )


def test_every_backup_is_a_method() -> None:
    assert all(how.backup in {None, *METHODS} for how in METHODS.values())
