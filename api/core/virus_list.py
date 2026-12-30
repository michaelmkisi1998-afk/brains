"""Refreshes the virus list of the live sandbox, every day. On this PC "npm run virus-list" does."""

from core import jobs
from core.models import Job
from core.settings import SandboxSettings

KIND = "virus_list"


@jobs.handles(KIND, "slow")
def refresh(_: Job) -> None:
    chosen = SandboxSettings()
    if chosen.sandbox == "modal":
        from core.sandbox_live import refresh_virus_list

        refresh_virus_list(chosen)
