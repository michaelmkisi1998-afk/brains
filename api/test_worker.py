"""Every job that is written somewhere must also be known to the worker."""

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent


def test_the_worker_knows_every_job() -> None:
    written: set[str] = set()
    for folder in ("ai", "core", "modules"):
        for file in (HERE / folder).rglob("*.py"):
            if not file.name.startswith("test_"):
                found = re.findall(r"^@jobs\.handles\((\"\w+\"|\w+)", file.read_text("utf-8"), re.M)
                written |= {name.strip('"') for name in found}
    assert "mock_exam" in written
    # In a program of its own, because the tests have already loaded every module.
    ask = "import worker; from core.jobs import _handlers; print(*_handlers)"
    hidden = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    done = subprocess.run(  # noqa: S603
        [sys.executable, "-c", ask],
        cwd=HERE,
        capture_output=True,
        text=True,
        check=True,
        creationflags=hidden,
    )
    known = set(done.stdout.split())
    named = {"KIND": "response_table"}  # Its name is kept in a constant.
    assert {named.get(name, name) for name in written} <= known
