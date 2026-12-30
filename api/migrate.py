"""The one command before each release: python migrate.py

Brings the database up to date, then loads the university rules. Safe to repeat. It is the only
program with the connection of the database's owner, and it needs no other setting.
"""

import sys
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from core.live_check import check
from core.settings import OwnerSettings
from modules.rule_pack import loader

EVERY_TIME = """
DO $$ BEGIN
  -- Migration 0012 did this once, but it belongs to the database, and no backup holds it.
  EXECUTE format('REVOKE TEMPORARY ON DATABASE %I FROM PUBLIC', current_database());
  IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'brains_backup') THEN
    GRANT USAGE ON SCHEMA public TO brains_backup;
    GRANT SELECT ON ALL TABLES IN SCHEMA public TO brains_backup;
    GRANT SELECT ON ALL SEQUENCES IN SCHEMA public TO brains_backup;
  END IF;
END $$
"""
"""A new table is unknown to brains_backup until now, and then no backup can be made."""


def migrate(url: str) -> int:
    engine = create_engine(url)
    try:
        with engine.connect() as lock:
            # Two at once would each try to make the same tables.
            lock.execute(text("SELECT pg_advisory_lock(hashtext('brains migrations'))"))
            command.upgrade(Config(Path(__file__).with_name("alembic.ini")), "head")
            with engine.begin() as c:
                c.execute(text(EVERY_TIME))
            return loader.load(url)
    finally:
        engine.dispose()


if __name__ == "__main__":
    check("migrate")
    private = OwnerSettings()  # pyright: ignore[reportCallIssue]
    added = migrate(private.migration_url.get_secret_value())
    sys.stdout.write(f"The database is up to date. {added} new rule packs.\n")
