import subprocess
from collections.abc import Callable
from pathlib import Path
from threading import Timer
from uuid import UUID, uuid4

import pytest

from core import sandbox
from core.sandbox import SandboxError, _run, docx_to_pdf  # pyright: ignore[reportPrivateUsage]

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


def test_the_sandbox_gets_no_folder_and_no_settings() -> None:
    source = Path(__file__).with_name("sandbox.py").read_text(encoding="utf-8")
    assert not any(
        word in source for word in ('"--mount"', '"--volume"', '"-v"', '"--env"', '"-e"')
    )
