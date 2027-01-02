"""The background worker: celery -A worker worker -Q quick,slow"""

import os
from uuid import UUID

from core import accounts as accounts  # Registers its jobs.
from core import files as files
from core import live_check
from core import virus_list as virus_list  # Registers its job.
from core.jobs import run
from core.logs import set_up_logs
from core.queue import celery
from modules.documents import changes as changes  # Lets approved solutions reach the text.
from modules.documents import service as service  # Registers its job.
from modules.exports import records as records  # Registers its job.
from modules.exports import response as response  # Registers its job.
from modules.exports.service import make as make  # Registers its job.
from modules.hq import markers as markers  # Registers its job.
from modules.hq import purge as purge  # Registers its job.
from modules.mock_exam.service import start as start  # Registers its job.
from modules.projects import models as models  # Files and jobs link to its table.
from modules.references import claims as claims  # Registers its job.
from modules.reports import drafting as drafting  # Registers its job.
from modules.rule_pack.models import School as School  # A project links to its table.

set_up_logs()
# Each live worker has only the keys that its own jobs need. This says which one it is.
live_check.check("slow" if os.environ.get("BRAINS_WORKER") == "slow" else "quick")
app = celery()


@app.task(name="run")  # pyright: ignore[reportUnknownMemberType, reportUntypedFunctionDecorator]
def run_job(job_id: str) -> None:
    run(UUID(job_id))
