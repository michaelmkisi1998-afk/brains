"""Run risky work in a container with no network, no keys, no shared folder and hard limits.

The one thing shared is the virus list, which the container can read but not change.

Here that container is Docker's. The live worker is itself in a container and cannot start others,
so there the same scripts run in core/sandbox_live.py.
"""

import subprocess
from contextlib import suppress
from threading import Event, Thread, Timer
from typing import IO, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, ValidationError, model_validator

from core.settings import SandboxSettings

IMAGE = "brains-sandbox:dev"
MOST_BYTES = 100 * 1024 * 1024
PDF_FILTER = (
    'pdf:writer_pdf_Export:{"ExportBookmarksToPDFDestination":{"type":"boolean","value":"true"}}'
)
# Naming the input type stops LibreOffice from guessing and opening something else.
TO_PDF = (
    'cat > /tmp/in.docx && timeout --kill-after=5 "$1" soffice --headless '
    '--infilter="MS Word 2007 XML" --convert-to "$2" '
    "--outdir /tmp /tmp/in.docx >/dev/null && cat /tmp/in.pdf"
)
VIRUS_LIST = "type=volume,source=brains_clamav,target=/var/lib/clamav,readonly,volume-nocopy"
"""Refreshed by "npm run virus-list", which never sees an uploaded file."""
CHECK = 'exec timeout --kill-after=5 "$1" python3 -I /opt/check_file.py "$2"'
READ = 'exec timeout --kill-after=5 "$1" python3 -I /opt/brains/sandbox/read_file.py "$2" "$1"'
MEASURE = 'exec timeout --kill-after=5 "$1" python3 -I /opt/brains/sandbox/measure_pdf.py'
MOST_CONTENT = 64 * 1024 * 1024

FileType = Literal["docx", "pdf"]
MediaType = Literal["jpeg", "png", "webp", "heic", "m4a", "3gp", "mp3", "wav", "ogg", "amr"]
"""What a phone records."""
Reason = Literal[
    "wrong_type",
    "old_word",
    "broken",
    "encrypted",
    "macros",
    "active",
    "remote",
    "bomb",
    "nested",
    "names",
    "virus",
]


class SandboxError(RuntimeError):
    pass


class NoVirusList(SandboxError):
    """It is missing or over 7 days old, so no file can be called clean."""


def _command(
    name: str, script: str, seconds: int, arguments: tuple[str, ...], memory: str, scan: bool
) -> list[str]:
    return [
        *("docker", "run", "--rm", "--interactive", "--name", name),
        *("--network", "none", "--read-only", "--cap-drop", "ALL"),
        *("--security-opt", "no-new-privileges"),
        *("--tmpfs", "/tmp:size=512m", "--tmpfs", "/home/sandbox:uid=10001,size=64m"),  # noqa: S108
        *("--memory", memory, "--cpus", "2", "--pids-limit", "256"),
        *(("--mount", VIRUS_LIST) if scan else ()),
        *(IMAGE, "sh", "-c", script, "sh", str(seconds), *arguments),
    ]


def _run(
    script: str,
    data: bytes,
    seconds: int,
    *arguments: str,
    memory: str = "2g",
    scan: bool = False,
    most: int | None = None,
) -> bytes:
    """Send `data` in and read the answer back, without sharing any folder."""
    most = most or MOST_BYTES
    chosen = SandboxSettings()
    if chosen.sandbox == "modal":
        from core import sandbox_live  # Its package is large, and only the live worker needs it.

        megabytes = int(memory.removesuffix("g")) * 1024
        return sandbox_live.run(
            chosen, script, data, seconds, arguments, megabytes=megabytes, scan=scan, most=most
        )
    name = f"brains-sandbox-{uuid4().hex}"
    command = _command(name, script, seconds, arguments, memory, scan)
    with subprocess.Popen(  # noqa: S603
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    ) as process:
        assert process.stdin  # noqa: S101
        assert process.stdout  # noqa: S101
        stopped = Event()

        def stop() -> None:
            stopped.set()
            process.kill()  # First, because Docker waits for a client that has stopped reading.
            # Stopping the docker command does not stop the container.
            subprocess.run(["docker", "rm", "--force", name], capture_output=True, check=False)  # noqa: S603, S607

        clock = Timer(seconds + 30, stop)
        clock.start()
        sender = Thread(target=_send, args=(process.stdin, data), daemon=True)
        sender.start()
        try:
            answer = process.stdout.read(most + 1)
            if len(answer) > most:
                stop()
                raise SandboxError("The sandbox sent back too much")
            code = process.wait()
        finally:
            clock.cancel()
            clock.join()  # Any clean-up it started must finish first.
    if stopped.is_set():
        raise SandboxError("The sandbox took too long")
    if code != 0:
        raise SandboxError(f"The sandbox failed with code {code}")
    return answer


def _send(pipe: IO[bytes], data: bytes) -> None:
    # The container may stop before it has read everything. Its exit code tells the story.
    with suppress(OSError), pipe:
        pipe.write(data)


def docx_to_pdf(docx: bytes, seconds: int = 120) -> bytes:
    pdf = _run(TO_PDF, docx, seconds, PDF_FILTER)
    if not pdf.startswith(b"%PDF-"):
        raise SandboxError("The sandbox did not return a usable PDF")
    return pdf


class _Answer(BaseModel):
    """All that the check may say. It never holds words from the file."""

    model_config = ConfigDict(extra="forbid", strict=True)

    result: Literal["clean", "refused", "no_definitions"]
    reason: Reason | None = None

    @model_validator(mode="after")
    def _agrees(self) -> "_Answer":
        if (self.result == "refused") != (self.reason is not None):
            raise ValueError("A refusal has a reason, and nothing else does")
        return self


def check_file(data: bytes, type: FileType | MediaType, seconds: int = 240) -> Reason | None:
    """Why the file is refused, or None if it is clean. Any other ending raises an error."""
    # ClamAV holds its whole list in memory. Its makers ask for 3 GB or more.
    raw = _run(CHECK, data, seconds, type, memory="3g", scan=True, most=200)
    try:
        answer = _Answer.model_validate_json(raw)
    except ValidationError:
        raise SandboxError("The sandbox gave an unknown answer") from None
    if answer.result == "no_definitions":
        raise NoVirusList("Run: npm run virus-list")
    return answer.reason


def read_file(data: bytes, type: FileType, seconds: int = 900) -> bytes:
    """The words, tables and pictures of a file, as JSON that nobody has checked yet.

    Use modules.documents.importer, which checks it. A file with typed words gets 5 minutes, and
    only one with scanned pages gets all of `seconds`.
    """
    return _run(READ, data, seconds, type, most=MOST_CONTENT)


def measure_pdf(data: bytes, seconds: int = 240) -> bytes:
    """Where every line and picture stands on the page, as JSON that nobody has checked yet."""
    return _run(MEASURE, data, seconds, most=MOST_CONTENT)
