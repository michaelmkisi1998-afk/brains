"""Run risky work in a container with no network, no keys, no shared folder and hard limits."""

import subprocess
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
    '--outdir /tmp /tmp/in.docx >/dev/null && head -c "$3" /tmp/in.pdf'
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
    try:
        done = subprocess.run(  # noqa: S603
            command,
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=seconds + 30,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        # Stopping the docker command does not stop the container.
        subprocess.run(["docker", "rm", "--force", name], capture_output=True, check=False)  # noqa: S603, S607
        raise SandboxError("The sandbox took too long") from error
    if done.returncode != 0:
        raise SandboxError(f"The sandbox failed with code {done.returncode}")
    return done.stdout


def docx_to_pdf(docx: bytes, seconds: int = 120) -> bytes:
    pdf = _run(TO_PDF, docx, seconds, PDF_FILTER, str(MOST_BYTES + 1))
    if len(pdf) > MOST_BYTES or not pdf.startswith(b"%PDF-"):
        raise SandboxError("The sandbox did not return a usable PDF")
    return pdf
