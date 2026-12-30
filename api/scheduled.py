"""What the host's clock starts, in UTC: python scheduled.py hourly, or daily

It only knocks at the API's private address. Every address here is safe to call twice.
"""

import os
import sys
import time
from collections.abc import Callable
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from urllib.parse import urlsplit

from core.live_check import check

WORK = {
    "hourly": ("/api/internal/sweep-jobs", "/api/internal/alert"),
    "daily": ("/api/internal/daily",),
}
TRIES = 5
WAIT = 15
"""Seconds. A new release may be starting just now."""


def call(address: str, path: str, secret: str) -> int:
    """The answer's status. It never follows a redirect, which would carry the secret along."""
    url = urlsplit(address)
    kind = HTTPSConnection if url.scheme == "https" else HTTPConnection
    link = kind(url.hostname or "", url.port, timeout=60)
    try:
        link.request("POST", path, headers={"x-schedule-secret": secret, "content-length": "0"})
        return link.getresponse().status
    finally:
        link.close()


def main(when: str, env: dict[str, str], sleep: Callable[[float], None] = time.sleep) -> int:
    missing = [n for n in ("BRAINS_API_URL", "BRAINS_SCHEDULE_SECRET") if not env.get(n)]
    if when not in WORK or missing:
        sys.stderr.write(f"Say hourly or daily. Missing: {', '.join(missing) or 'nothing'}\n")
        return 2
    failed = 0
    for path in WORK[when]:  # The second is tried even if the first fails.
        answer = "no answer"
        for left in reversed(range(TRIES)):
            try:
                answer = str(call(env["BRAINS_API_URL"], path, env["BRAINS_SCHEDULE_SECRET"]))
            except (OSError, HTTPException) as error:
                answer = type(error).__name__
            if answer == "200" or not left:
                break
            sleep(WAIT)
        sys.stdout.write(f"{path}: {answer}\n")
        failed += answer != "200"
    return 1 if failed else 0


if __name__ == "__main__":
    check("clock")
    sys.exit(main(sys.argv[1] if len(sys.argv) == 2 else "", dict(os.environ)))
