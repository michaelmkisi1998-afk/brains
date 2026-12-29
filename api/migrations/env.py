"""Runs migrations as the database owner, on the direct connection, never the pooled one."""

from alembic import context
from sqlalchemy import create_engine, text

from core import models as core_models
from core.database import Base
from core.settings import OwnerSettings
from modules.documents import models as document_models
from modules.exports import models as export_models
from modules.missions import models as mission_models
from modules.projects import models as project_models
from modules.rule_pack import models as rule_models

TABLES = (
    *(core_models, project_models, document_models),
    *(rule_models, export_models, mission_models),
)

url = OwnerSettings().migration_url.get_secret_value()  # pyright: ignore[reportCallIssue]
with create_engine(url).connect() as connection:
    connection.execute(text("SET lock_timeout = '5s'"))
    connection.commit()
    context.configure(connection, target_metadata=Base.metadata, transaction_per_migration=True)
    with context.begin_transaction():
        context.run_migrations()
