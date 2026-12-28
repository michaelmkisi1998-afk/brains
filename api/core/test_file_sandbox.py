"""Files checked in the real sandbox, with the real virus scanner. Run one at a time, for memory."""

import subprocess
import sys
import time
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from uuid import UUID

import httpx2 as httpx
import pytest
from pypdf import PdfWriter
from pypdf.actions import JavaScript
from sqlalchemy import Engine

from conftest import Post, Researcher
from core import files_for_tests as made
from core import jobs, sandbox
from core.sandbox import (
    NoVirusList,
    Reason,
    SandboxError,
    _run,  # pyright: ignore[reportPrivateUsage]
    check_file,
)
from core.test_files import later, mine, project, row, upload

pytestmark = [pytest.mark.sandbox, pytest.mark.xdist_group("virus-scan")]


def active_pdf(attached: bytes = b"", script: str = "") -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(200, 200)
    if attached:
        writer.add_attachment("note.txt", attached)
    if script:
        writer.add_open_action(JavaScript(script))
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


@pytest.mark.parametrize(
    ("data", "type"), [(made.word(), "docx"), (made.pdf(pages=3), "pdf")], ids=["word", "pdf"]
)
def test_a_good_file_is_clean(data: bytes, type: sandbox.FileType) -> None:
    assert check_file(data, type) is None


@pytest.mark.parametrize(
    ("data", "type", "reason"),
    [
        (made.small_word({"word/media/a.bin": made.EICAR}), "docx", "virus"),
        (active_pdf(made.EICAR), "pdf", "active"),
    ],
    ids=["word", "pdf"],
)
def test_the_test_virus_is_refused(data: bytes, type: sandbox.FileType, reason: Reason) -> None:
    """A PDF with any file attached is refused before the scan."""
    assert check_file(data, type) == reason


BAD: dict[str, tuple[bytes, sandbox.FileType, Reason]] = {
    "word called pdf": (made.word(), "pdf", "wrong_type"),
    "pdf called word": (made.pdf(), "docx", "wrong_type"),
    "test virus alone": (made.EICAR, "docx", "wrong_type"),
    "archive bomb": (made.bomb(), "docx", "bomb"),
    "macros": (made.small_word({"word/vbaProject.bin": b"x"}), "docx", "macros"),
    "locked word": (made.locked_word(), "docx", "encrypted"),
    "locked pdf": (made.pdf("secret"), "pdf", "encrypted"),
    "pdf locked for its owner": (made.pdf(owner_password="secret"), "pdf", "encrypted"),  # noqa: S106
    "pdf with a harmless attachment": (active_pdf(b"hello"), "pdf", "active"),
    "pdf with a program": (active_pdf(script="app.alert(1)"), "pdf", "active"),
    "pdf with something after its end": (made.pdf() + b"PK extra", "pdf", "broken"),
    "pdf cut short": (made.pdf()[:-30], "pdf", "broken"),
    "pdf of rubbish": (b"%PDF-1.7\n" + b"x" * 500 + b"\n%%EOF", "pdf", "broken"),
    "unsafe names": (made.small_word({"../../x": b"x"}), "docx", "names"),
}


@pytest.mark.parametrize(("data", "type", "reason"), BAD.values(), ids=BAD.keys())
def test_a_bad_file_is_refused(data: bytes, type: sandbox.FileType, reason: Reason) -> None:
    assert check_file(data, type) == reason


def test_no_file_is_clean_without_a_new_virus_list(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sandbox, "VIRUS_LIST", "type=tmpfs,target=/var/lib/clamav")
    with pytest.raises(NoVirusList):
        check_file(made.word(), "docx")
    old = "ClamAV-VDB:01 Jan 2020 07-00 +0000:1:2:90:sum:sign:builder:1577862000"
    write = f"for n in main daily; do echo '{old}' > /var/lib/clamav/$n.cvd; done; "
    monkeypatch.setattr(sandbox, "CHECK", write + sandbox.CHECK)
    with pytest.raises(NoVirusList):
        check_file(made.word(), "docx")


def test_a_check_that_takes_too_long_is_not_clean() -> None:
    with pytest.raises(SandboxError, match="124"):
        check_file(made.word(), "docx", seconds=1)


def test_the_virus_list_cannot_be_changed_from_inside() -> None:
    script = (
        "ls /var/lib/clamav; touch /var/lib/clamav/x 2>/dev/null && echo wrote; ls /sys/class/net"
    )
    seen = _run(script, b"", 20, scan=True).decode().split()
    assert "wrote" not in seen
    assert any(name.startswith("daily.") for name in seen)
    assert seen[-1] == "lo"


def containers() -> set[str]:
    command = ["docker", "ps", "-q", "--filter", "name=brains-sandbox-"]
    return set(subprocess.run(command, capture_output=True, check=True, text=True).stdout.split())  # noqa: S603


@pytest.mark.usefixtures("bucket")
def test_a_worker_really_killed_during_the_check(
    researcher: Researcher, post: Post, owner: Engine
) -> None:
    """The whole way: link, waiting area, sandbox, permanent copy, download."""
    client = researcher("files-sandbox@example.com")
    data = made.word("Utafiti " * 2000)
    address = upload(client, project(client), data)

    def worker(job: UUID) -> subprocess.Popen[bytes]:
        """In its own process, where the API has loaded nothing for it."""
        code = "import sys, uuid, worker; from core import jobs; jobs.run(uuid.UUID(sys.argv[1]))"
        command = [sys.executable, "-c", code, str(job)]
        return subprocess.Popen(command, cwd=Path(__file__).parents[1])  # noqa: S603

    before = containers()
    first = worker(post.waiting[-1])
    end = time.monotonic() + 60
    while not containers() - before:
        assert time.monotonic() < end, "The check did not start"
        assert first.poll() is None, "The worker stopped by itself"
        time.sleep(0.2)
    first.kill()
    first.wait()
    post.waiting.clear()
    assert row(address).status == "scanning"
    later(owner, address, 0.5)
    jobs.sweep()
    assert len(post.waiting) == 1
    assert worker(post.waiting.pop()).wait(120) == 0
    assert client.get(address).json()["status"] == "clean"
    got = httpx.get(client.get(f"{address}/download").json()["url"]).content
    assert sha256(got).digest() == sha256(data).digest()
    assert mine(address) == {row(address).storage_key}
