"""Functions used by row security and triggers"""

from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    op.execute("""
CREATE FUNCTION brains_project() RETURNS uuid LANGUAGE sql STABLE AS $$
  SELECT nullif(current_setting('app.project_id', true), '')::uuid $$;
CREATE FUNCTION brains_user() RETURNS uuid LANGUAGE sql STABLE AS $$
  SELECT nullif(current_setting('app.user_id', true), '')::uuid $$;

-- Updates the time and version of a changed row.
CREATE FUNCTION brains_touch() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  NEW.updated_at := now();
  NEW.row_version := OLD.row_version + 1;
  RETURN NEW;
END $$;

GRANT USAGE ON SCHEMA public TO brains_app, brains_privacy;
""")


def downgrade() -> None:
    op.execute("""
DROP FUNCTION brains_touch(), brains_user(), brains_project();
REVOKE USAGE ON SCHEMA public FROM brains_app, brains_privacy;
""")
