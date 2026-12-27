"""The module rules from the architecture, checked on the real imports."""

import ast
from pathlib import Path

import pytest

API = Path(__file__).parents[1]
LAYERS = [
    {"projects", "documents", "research", "rule_pack", "solutions"},
    {"analysis", "qualitative", "datasets", "fieldwork", "instruments", "references"},
    {"audit", "mock_exam", "feedback"},
    {"exports", "reports"},
]
LEVEL = {name: level for level, names in enumerate(LAYERS) for name in names}
OPEN = {"service", "schemas"}  # What one module may use from another.


def imports(source: str) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            found |= {node.module, *(f"{node.module}.{a.name}" for a in node.names)}
    return found


def faults(module: str | None, source: str) -> list[str]:
    """`module` is None for code in core/ or ai/."""
    out: list[str] = []
    for name in sorted(imports(source)):
        parts = name.split(".")
        if parts[0] != "modules" or len(parts) < 3 or parts[1] == module:
            continue
        other, piece = parts[1], parts[2]
        if module is None:
            out.append(f"core and ai may not import {name}")
        elif piece not in OPEN:
            out.append(f"{module} may not use {name}: go through its service")
        elif LEVEL[other] > LEVEL[module]:
            out.append(f"{module} may not call up to {other}")
        elif module == "solutions":
            out.append(f"solutions may not import {name}")
    return sorted(set(out))


def test_every_file_keeps_the_rules() -> None:
    problems: list[str] = []
    for path in API.glob("modules/*/*.py"):
        assert path.parent.name in LEVEL, f"{path.parent.name} is not an approved module"
        problems += faults(path.parent.name, path.read_text(encoding="utf-8"))
    for path in [*API.glob("core/*.py"), *API.glob("ai/*.py")]:
        problems += faults(None, path.read_text(encoding="utf-8"))
    assert problems == []


@pytest.mark.parametrize(
    ("module", "source"),
    [
        ("documents", "from modules.exports.service import export"),
        ("exports", "from modules.documents.models import Document"),
        ("solutions", "from modules.documents.service import save"),
        (None, "from modules.projects import service"),
    ],
)
def test_a_forbidden_import_is_caught(module: str | None, source: str) -> None:
    assert faults(module, source)


def test_an_allowed_import_passes() -> None:
    assert faults("exports", "from modules.documents.service import read") == []
