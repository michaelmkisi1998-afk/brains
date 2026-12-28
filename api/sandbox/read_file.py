"""Turns a Word or PDF file into DocumentContent. Runs only inside the sandbox image.

    python3 -I read_file.py docx|pdf SECONDS

The file comes in on stdin. The answer is {"content": ...}, or {"cannot": reason} for a file that
will never be read. Any other ending means that the sandbox failed, so it is worth trying again.

The work is done in a second process, because a hostile file can crash or freeze the first.
"""

import contextlib
import json
import subprocess
import sys
import time
from importlib import import_module
from pathlib import Path
from typing import Any

# These parts of Python are only on Linux, so the type check on Windows does not know them.
resource: Any = import_module("resource")
signal: Any = import_module("signal")

sys.path[:0] = ["/opt/brains", "/opt/packages"]

IN = "/tmp/in."  # noqa: S108
OUT = Path("/tmp/out.json")  # noqa: S108
SECONDS = 300
"""For a file with words. A file with scanned pages gets all the time there is."""
MOST_MEMORY = 1700 * 1024 * 1024
MOST_OUT = 60 * 1024 * 1024


def cannot(reason: str, error: BaseException | None = None) -> bytes:
    """Says where the reader stopped, but nothing from the file."""
    answer: dict[str, object] = {"cannot": reason}
    trace = error.__traceback__ if error else None
    while trace:
        name = Path(trace.tb_frame.f_code.co_filename)
        if "/opt/brains" in str(name):
            answer |= {"file": name.stem, "line": trace.tb_lineno}
        trace = trace.tb_next
    return json.dumps(answer).encode()


def work(kind: str, seconds: int) -> bytes:
    from modules.documents.reader import read_docx
    from sandbox.draft import CannotRead
    from sandbox.read_pdf import read_pdf
    from sandbox.word_pages import check_pages

    source, began = Path(IN + kind), time.monotonic()

    def more_time() -> None:
        signal.alarm(max(int(seconds - (time.monotonic() - began)), 1))

    try:
        if kind == "docx":
            content = read_docx(source)
            check_pages(content, source)
        else:
            content = read_pdf(source, more_time)
        out = b'{"content":' + content.model_dump_json().encode() + b"}"
        return out if len(out) <= MOST_OUT else cannot("too_big")
    except CannotRead as error:
        return cannot(error.reason, error.__cause__)
    except MemoryError:
        return cannot("too_big")
    except (OSError, subprocess.SubprocessError):
        raise  # A full disk or a missing program is not the file's fault.
    except Exception as error:
        return cannot("broken", error)


def main() -> None:
    kind, seconds = sys.argv[-2], int(sys.argv[-1]) - 15
    if kind not in ("docx", "pdf"):
        sys.exit(2)
    if sys.argv[1] == "--inside":
        # Without a handler the alarm ends the process at once, even in the middle of a picture.
        signal.alarm(min(SECONDS, seconds))
        resource.setrlimit(resource.RLIMIT_AS, (MOST_MEMORY, resource.RLIM_INFINITY))
        OUT.write_bytes(work(kind, seconds))
        return
    Path(IN + kind).write_bytes(sys.stdin.buffer.read())
    done = subprocess.run(  # noqa: S603
        [sys.executable, "-I", __file__, "--inside", kind, sys.argv[-1]],
        check=False,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    crashes = {
        signal.SIGALRM: "too_slow",
        signal.SIGKILL: "too_big",  # The container ran out of memory.
        signal.SIGSEGV: "broken",
        signal.SIGABRT: "broken",
        signal.SIGBUS: "broken",
        signal.SIGFPE: "broken",
    }
    if done.returncode == 0:
        answer = OUT.read_bytes()
    elif -done.returncode in crashes:
        answer = cannot(crashes[signal.Signals(-done.returncode)])
    else:
        sys.exit(1)
    with contextlib.suppress(BrokenPipeError):
        sys.stdout.buffer.write(answer)
        sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
