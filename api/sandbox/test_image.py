"""What goes into the sandbox image."""

import re
import tomllib
from fnmatch import fnmatch
from pathlib import Path

API = Path(__file__).parents[1]


def test_the_image_has_the_same_versions_as_the_lock_file() -> None:
    lock = tomllib.loads((API / "uv.lock").read_text(encoding="utf-8"))
    locked = {p["name"]: p for p in lock["package"]}
    text = (API / "sandbox" / "requirements.txt").read_text(encoding="utf-8")
    wanted = re.findall(r"^([\w-]+)==(\S+)((?: \\\n    --hash=\S+)+)", text, re.MULTILINE)
    assert [name for name, *_ in wanted] == ["pdfminer-six", "pdfplumber", "pypdfium2"]
    for name, version, hashes in wanted:
        assert locked[name]["version"] == version
        known = {wheel["hash"] for wheel in locked[name]["wheels"]}
        assert set(re.findall(r"--hash=(\S+)", hashes)) <= known


def test_only_named_files_can_reach_the_image() -> None:
    rules = (API / "sandbox" / "Dockerfile.dockerignore").read_text(encoding="utf-8").splitlines()
    rules = [rule for rule in rules if rule and not rule.startswith("#")]
    assert rules[0] == "*"

    def sent(name: str) -> bool:
        kept = False
        for rule in rules:
            if fnmatch(name, rule.removeprefix("!")):
                kept = rule.startswith("!")
        return kept

    files = {p.relative_to(API).as_posix() for p in API.glob("sandbox/*") if p.is_file()}
    files |= {p.relative_to(API).as_posix() for p in API.glob("modules/*/*.py")}
    assert {name for name in files if sent(name)} == {
        "modules/documents/reader.py",
        "modules/documents/schemas.py",
        "sandbox/check_file.py",
        "sandbox/draft.py",
        "sandbox/measure_pdf.py",
        "sandbox/numbering.py",
        "sandbox/page_lines.py",
        "sandbox/pictures.py",
        "sandbox/read_file.py",
        "sandbox/read_pdf.py",
        "sandbox/read_scan.py",
        "sandbox/requirements.txt",
        "sandbox/word_pages.py",
    }
    assert not any(sent(name) for name in (".env", "../.env", ".venv/x.py", "core/settings.py"))
