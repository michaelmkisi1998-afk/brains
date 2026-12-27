"""A real worker with one slow job, used only by test_jobs.py."""

import time
from pathlib import Path

from core.jobs import handles
from core.models import Job
from worker import app as app


@handles("slow_test", "slow")
def slow(job: Job) -> None:
    log = Path(job.input["log"])
    with log.open("a", newline="\n") as f:
        f.write("started\n")
    while not Path(job.input["gate"]).exists():
        time.sleep(0.05)
    with log.open("a", newline="\n") as f:
        f.write("finished\n")


HANDLER = slow
