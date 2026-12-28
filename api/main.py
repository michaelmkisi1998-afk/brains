"""The BRAINS API: uvicorn main:app"""

from fastapi import FastAPI

from core import requests
from core.logs import set_up_logs
from core.routes import router as core_routes
from core.settings import settings
from modules.documents.document_routes import router as document_routes
from modules.documents.routes import router as file_routes
from modules.exports.routes import router as export_routes
from modules.hq.routes import router as hq_routes
from modules.projects.routes import router as project_routes
from modules.rule_pack.routes import router as rule_routes

set_up_logs()
settings()  # Stops at once if a setting is missing.
app = FastAPI(
    title="BRAINS",
    version="1",
    openapi_url=None if settings().secure else "/api/openapi.json",
    docs_url=None,
    redoc_url=None,
)
requests.install(app)
app.include_router(core_routes)
app.include_router(project_routes)
app.include_router(file_routes)
app.include_router(document_routes)
app.include_router(rule_routes)
app.include_router(export_routes)
app.include_router(hq_routes)
