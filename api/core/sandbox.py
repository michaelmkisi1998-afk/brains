"""Run risky work in a container with no network, no keys, no shared folder and hard limits."""

import subprocess
from contextlib import suppress
from threading import Event, Thread, Timer
from typing import IO
from uuid import uuid4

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


class SandboxError(RuntimeError):
    pass


def _run(script: str, data: bytes, seconds: int, *arguments: str) -> bytes:
    """Send `data` in and read the answer back, without sharing any folder."""
    name = f"brains-sandbox-{uuid4().hex}"
    command = [
        *("docker", "run", "--rm", "--interactive", "--name", name),
        *("--network", "none", "--read-only", "--cap-drop", "ALL"),
        *("--security-opt", "no-new-privileges"),
        *("--tmpfs", "/tmp:size=512m", "--tmpfs", "/home/sandbox:uid=10001,size=64m"),  # noqa: S108
        *("--memory", "2g", "--cpus", "2", "--pids-limit", "256"),
        *(IMAGE, "sh", "-c", script, "sh", str(seconds), *arguments),
    ]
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
            answer = process.stdout.read(MOST_BYTES + 1)
            if len(answer) > MOST_BYTES:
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
