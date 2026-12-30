"""The shared cases of the form rules. web/lib/form-rules.test.ts reads the same file."""

import json
from pathlib import Path
from typing import Any

import pytest

from modules.instruments.form_rules import is_date, look

SHARED = json.loads(Path(__file__).with_name("form-cases.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", SHARED["cases"], ids=lambda c: c["name"])
def test_the_server_agrees_with_the_shared_cases(case: dict[str, Any]) -> None:
    form = SHARED["forms"][case["form"]]
    seen = look(form, case["answers"], case["consent"], SHARED["today"])
    assert seen.visible == case["visible"]
    # As text, because Python thinks that 1, 1.0 and True are the same.
    assert json.dumps(seen.values) == json.dumps(case["values"])
    assert seen.faults == case["faults"]


@pytest.mark.parametrize(
    ("day", "real"),
    [
        ("2024-02-29", True),
        ("2100-02-29", False),
        ("2000-02-29", True),
        ("2026-13-01", False),
        ("2026-04-31", False),
        ("0000-01-01", False),
        ("2026-1-1", False),
        ("2026-01-01\n", False),
    ],
)
def test_only_real_days_are_dates(day: str, real: bool) -> None:
    assert is_date(day) is real
