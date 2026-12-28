import subprocess
from collections.abc import Callable
from pathlib import Path
from threading import Timer
from uuid import UUID, uuid4

import pytest

from core import sandbox
from core.sandbox import (
    SandboxError,
    _command,  # pyright: ignore[reportPrivateUsage]
    _run,  # pyright: ignore[reportPrivateUsage]
    check_file,
    docx_to_pdf,
)

HANGS, FLOODS = uuid4(), uuid4()


@pytest.mark.sandbox
def test_a_file_that_is_not_a_document_is_refused() -> None:
    with pytest.raises(SandboxError):
        docx_to_pdf(b"\x00\x01 not a document")


@pytest.mark.sandbox
def test_nothing_inside_can_reach_the_network_or_keep_files() -> None:
    script = "ls /sys/class/net; touch /opt/x 2>/dev/null && echo wrote; id -u"
    assert _run(script, b"", 20).decode().split() == ["lo", "10001"]


@pytest.mark.sandbox
def test_a_container_that_hangs_is_removed(monkeypatch: pytest.MonkeyPatch) -> None:

    def soon(_: float, stop: Callable[[], None]) -> Timer:
        return Timer(5, stop)

    monkeypatch.setattr(sandbox, "Timer", soon)
    monkeypatch.setattr(sandbox, "uuid4", lambda: HANGS)
    with pytest.raises(SandboxError, match="too long"):
        _run("trap '' TERM; sleep 600", b"", 60)
    assert containers(HANGS) == b""


@pytest.mark.sandbox
def test_too_much_output_is_cut_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sandbox, "MOST_BYTES", 1000)
    monkeypatch.setattr(sandbox, "uuid4", lambda: FLOODS)
    with pytest.raises(SandboxError, match="too much"):
        _run("cat /dev/zero", b"", 20)
    assert containers(FLOODS) == b""


def containers(name: UUID) -> bytes:
    command = ["docker", "ps", "-q", "--filter", f"name=brains-sandbox-{name.hex}"]
    return subprocess.run(command, capture_output=True, check=True).stdout  # noqa: S603


def test_the_sandbox_gets_no_settings_and_shares_only_the_virus_list() -> None:
    for scan in (False, True):
        command = _command("name", "script", 1, (), "2g", scan)
        shared = [command[n + 1] for n, word in enumerate(command) if word == "--mount"]
        assert shared == ([sandbox.VIRUS_LIST] if scan else [])
        assert not {"--volume", "-v", "--env", "-e", "--env-file"} & set(command)
        assert command[command.index("--network") + 1] == "none"
    options = sandbox.VIRUS_LIST.split(",")
    assert {"type=volume", "source=brains_clamav", "readonly"} <= set(options)
    source = Path(__file__).with_name("sandbox.py").read_text(encoding="utf-8")
    assert source.count("--mount") == 1


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"clean",
        b"{}",
        b'{"result": "refused"}',
        b'{"result": "clean", "reason": "virus"}',
        b'{"result": "refused", "reason": "other"}',
        b'{"result": "clean", "note": "x"}',
        b'{"result": "clean"} {"result": "clean"}',
        b'{"result": 1}',
    ],
)
def test_an_unknown_answer_is_never_clean(monkeypatch: pytest.MonkeyPatch, raw: bytes) -> None:
    def run(*_: object, **__: object) -> bytes:
        return raw

    monkeypatch.setattr(sandbox, "_run", run)
    with pytest.raises(SandboxError, match="unknown answer"):
        check_file(b"", "pdf")


def test_each_kind_of_work_has_its_own_memory() -> None:
    command = _command("name", "script", 1, (), "3g", True)
    assert command[command.index("--memory") + 1] == "3g"
