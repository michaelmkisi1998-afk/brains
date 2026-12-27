import subprocess
from pathlib import Path

import pytest

from core.sandbox import SandboxError, _run, docx_to_pdf  # pyright: ignore[reportPrivateUsage]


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
    real = subprocess.run

    def quick(command: list[str], **options: object) -> object:
        if command[1] == "run":
            options["timeout"] = 5
        return real(command, **options)  # type: ignore[call-overload]

    monkeypatch.setattr(subprocess, "run", quick)
    with pytest.raises(SandboxError, match="too long"):
        _run("trap '' TERM; sleep 600", b"", 60)
    monkeypatch.undo()
    left = real(["docker", "ps", "-q", "--filter", "name=brains-sandbox-"], capture_output=True)
    assert left.stdout == b""


def test_the_sandbox_gets_no_folder_and_no_settings() -> None:
    source = Path(__file__).with_name("sandbox.py").read_text(encoding="utf-8")
    assert not any(
        word in source for word in ('"--mount"', '"--volume"', '"-v"', '"--env"', '"-e"')
    )
