"""Runs migrations as the database owner, on the direct connection, never the pooled one."""

from alembic import context
from sqlalchemy import create_engine, text

from ai import models as ai_models
from core import models as core_models
from core.database import Base
from core.settings import OwnerSettings
from modules.analysis import models as analysis_models
from modules.audit import models as audit_models
from modules.documents import models as document_models
from modules.exports import models as export_models
from modules.feedback import models as feedback_models
from modules.fieldwork import models as fieldwork_models
from modules.instruments import models as instrument_models
from modules.missions import models as mission_models
from modules.mock_exam import models as exam_models
from modules.projects import models as project_models
from modules.references import models as reference_models
from modules.research import models as research_models
from modules.rule_pack import models as rule_models
from modules.solutions import models as solution_models

TABLES = (
    *(ai_models, core_models, project_models, document_models),
    *(rule_models, export_models, mission_models),
    *(research_models, solution_models, audit_models, exam_models, feedback_models),
    *(reference_models, analysis_models, instrument_models, fieldwork_models),
)

url = OwnerSettings().migration_url.get_secret_value()  # pyright: ignore[reportCallIssue]
with create_engine(url).connect() as connection:
    connection.execute(text("SET lock_timeout = '5s'"))
    connection.commit()
    context.configure(connection, target_metadata=Base.metadata, transaction_per_migration=True)
    with context.begin_transaction():
        context.run_migrations()
