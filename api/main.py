"""The BRAINS API: uvicorn main:app"""

from fastapi import FastAPI

from ai.routes import router as ai_routes
from core import live_check, requests
from core.logs import set_up_logs
from core.routes import router as core_routes
from core.settings import settings
from modules.analysis.routes import router as analysis_routes
from modules.audit.routes import router as audit_routes
from modules.documents import changes as changes  # Lets approved solutions reach the text.
from modules.documents.document_routes import router as document_routes
from modules.documents.routes import router as file_routes
from modules.exports.routes import router as export_routes
from modules.feedback.routes import router as feedback_routes
from modules.fieldwork.routes import router as field_routes
from modules.fieldwork.sync_routes import router as sync_routes
from modules.hq.control_routes import router as control_routes
from modules.hq.look import look_app
from modules.hq.routes import router as hq_routes
from modules.hq.rulebook_routes import router as rulebook_routes
from modules.instruments.routes import router as instrument_routes
from modules.missions.routes import mine as service_routes
from modules.missions.routes import router as mission_routes
from modules.mock_exam.routes import router as inspection_routes
from modules.projects.routes import router as project_routes
from modules.references.routes import claim_router as claim_routes
from modules.references.routes import router as reference_routes
from modules.reports.routes import router as report_routes
from modules.research.routes import router as research_routes
from modules.rule_pack.routes import router as rule_routes
from modules.solutions.routes import router as solution_routes

set_up_logs()
live_check.check("api")
settings()  # Stops at once if a setting is missing.
app = FastAPI(
    title="BRAINS",
    version="1",
    openapi_url=None if settings().secure else "/api/openapi.json",
    docs_url=None,
    redoc_url=None,
)
requests.install(app)
PROJECT = [
    *(project_routes, file_routes, document_routes, rule_routes, export_routes, mission_routes),
    *(research_routes, solution_routes, audit_routes, inspection_routes, feedback_routes),
    *(analysis_routes, reference_routes, claim_routes, report_routes, instrument_routes),
    field_routes,
]
for router in (
    core_routes,
    ai_routes,
    service_routes,
    sync_routes,
    *PROJECT,
    hq_routes,
    control_routes,
    rulebook_routes,
):
    app.include_router(router)
app.mount("/api/look", look_app(PROJECT))
