"""Run risky work in a container with no network, no keys and hard limits."""

import subprocess
import tempfile
from pathlib import Path

IMAGE = "brains-sandbox:dev"
PDF_FILTER = (
    'pdf:writer_pdf_Export:{"ExportBookmarksToPDFDestination":{"type":"boolean","value":"true"}}'
)


class SandboxError(RuntimeError):
    pass


def docx_to_pdf(docx: bytes, seconds: int = 120) -> bytes:
    with tempfile.TemporaryDirectory(prefix="brains-") as folder:
        work = Path(folder)
        (work / "in.docx").write_bytes(docx)
        command = [
            *("docker", "run", "--rm", "--network", "none", "--read-only"),
            *("--tmpfs", "/tmp:size=256m", "--tmpfs", "/home/sandbox:uid=10001,size=64m"),  # noqa: S108
            *("--cap-drop", "ALL", "--security-opt", "no-new-privileges"),
            *("--memory", "2g", "--cpus", "2", "--pids-limit", "256"),
            *("--mount", f"type=bind,source={work},target=/work"),
            *(IMAGE, "timeout", str(seconds), "soffice", "--headless"),
            *("--convert-to", PDF_FILTER, "--outdir", "/work", "/work/in.docx"),
        ]
        done = subprocess.run(command, capture_output=True, timeout=seconds + 30, check=False)  # noqa: S603
        result = work / "in.pdf"
        if done.returncode != 0 or not result.exists():
            raise SandboxError(f"PDF step failed with code {done.returncode}")
        return result.read_bytes()
