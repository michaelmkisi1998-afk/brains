"""HQ: a look-only role, switches, invitations, tips, announcements and requests for help"""

from alembic import op

revision = "0012"
down_revision = "0011"

CONTENT = (
    "project_settings",
    "files",
    "documents",
    "document_sections",
    "section_versions",
    "document_versions",
    "document_version_sections",
    "project_rule_overrides",
    "export_packages",
    "export_artifacts",
)
"""What the owner may look at. A table that is not named here stays closed to that role, so
answers that identify people in a survey must never be added."""


def upgrade() -> None:
    op.execute("""
GRANT USAGE ON SCHEMA public TO brains_viewer;
GRANT SELECT ON institutions, rule_packs, rule_pack_rules TO brains_viewer;
GRANT SELECT ON projects, project_members TO brains_viewer;
CREATE POLICY viewer_access ON projects FOR SELECT TO brains_viewer USING (true);
CREATE POLICY viewer_access ON project_members FOR SELECT TO brains_viewer USING (true);

-- Switches for the whole app. One that is not here has its usual value.
CREATE TABLE app_settings (
  id uuid PRIMARY KEY,
  name text NOT NULL,
  value jsonb NOT NULL,
  changed_by uuid CONSTRAINT fk_app_settings_changed_by REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_app_settings_name ON app_settings (name);

-- Who may join while new accounts are by invitation.
CREATE TABLE invitations (
  id uuid PRIMARY KEY,
  email text NOT NULL CONSTRAINT ck_invitations_email CHECK (email = lower(email)),
  invited_by uuid CONSTRAINT fk_invitations_invited_by REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_invitations_email ON invitations (email);

CREATE TABLE tips (
  id uuid PRIMARY KEY,
  text_en text NOT NULL CONSTRAINT ck_tips_text_en CHECK (length(text_en) BETWEEN 1 AND 200),
  text_sw text CONSTRAINT ck_tips_text_sw CHECK (length(text_sw) BETWEEN 1 AND 200),
  position integer NOT NULL,
  is_on boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE INDEX ix_tips_q1 ON tips (position, id);
INSERT INTO tips (id, text_en, position) VALUES
  (uuidv7(), 'Already have a proposal? Choose Recover Intel and BRAINS will sort it into '
    'chapters.', 1),
  (uuidv7(), 'Save a version before a big change. You can always bring it back.', 2),
  (uuidv7(), 'Start anywhere. You do not have to finish Chapter One before Chapter Three.', 3),
  (uuidv7(), 'Choose your university once, and every export follows its page rules.', 4),
  (uuidv7(), 'Check your exported Word file before you send it to your supervisor.', 5);

-- A message from HQ to everyone.
CREATE TABLE announcements (
  id uuid PRIMARY KEY,
  text text NOT NULL CONSTRAINT ck_announcements_text CHECK (length(text) BETWEEN 1 AND 1000),
  made_by uuid CONSTRAINT fk_announcements_made_by REFERENCES users,
  ended_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_announcements_p1 ON announcements (created_at) WHERE ended_at IS NULL;

CREATE TABLE support_requests (
  id uuid PRIMARY KEY,
  user_id uuid NOT NULL
    CONSTRAINT fk_support_requests_user_id REFERENCES users ON DELETE CASCADE,
  message text NOT NULL
    CONSTRAINT ck_support_requests_message CHECK (length(message) BETWEEN 1 AND 5000),
  answer text CONSTRAINT ck_support_requests_answer CHECK (length(answer) BETWEEN 1 AND 5000),
  status text NOT NULL DEFAULT 'open'
    CONSTRAINT ck_support_requests_status CHECK (status IN ('open', 'closed')),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE INDEX ix_support_requests_q1 ON support_requests (user_id, created_at);
CREATE INDEX ix_support_requests_p1 ON support_requests (created_at) WHERE status = 'open';

CREATE TRIGGER t1_touch BEFORE UPDATE ON app_settings
  FOR EACH ROW EXECUTE FUNCTION brains_touch();
CREATE TRIGGER t1_touch BEFORE UPDATE ON tips
  FOR EACH ROW EXECUTE FUNCTION brains_touch();
CREATE TRIGGER t1_touch BEFORE UPDATE ON support_requests
  FOR EACH ROW EXECUTE FUNCTION brains_touch();

GRANT SELECT, INSERT, UPDATE ON app_settings, support_requests TO brains_app;
GRANT SELECT, INSERT, DELETE ON invitations TO brains_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON tips TO brains_app;
GRANT SELECT, INSERT ON announcements TO brains_app;
GRANT UPDATE (ended_at) ON announcements TO brains_app;
GRANT SELECT, DELETE ON support_requests, invitations TO brains_privacy;

-- Nobody needs temporary tables. They could stand in front of a real one in a function that
-- works with the owner's rights, so such a function also names its schema.
DO $$ BEGIN
  EXECUTE format('REVOKE TEMPORARY ON DATABASE %I FROM PUBLIC', current_database());
END $$;
-- Only a total, because row security rightly hides each project's files from HQ.
CREATE FUNCTION brains_storage_used() RETURNS bigint LANGUAGE sql STABLE SECURITY DEFINER
  SET search_path = '' AS $$
  SELECT coalesce(sum(bytes), 0)::bigint FROM public.files WHERE status <> 'purged' $$;
REVOKE ALL ON FUNCTION brains_storage_used() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION brains_storage_used() TO brains_app;
""")
    for table in CONTENT:
        only = " AND sensitivity = 'project'" if table == "files" else ""
        op.execute(f"""
GRANT SELECT ON {table} TO brains_viewer;
CREATE POLICY viewer_access ON {table} FOR SELECT TO brains_viewer
  USING (project_id = (SELECT brains_project()){only});
""")


def downgrade() -> None:
    op.execute("""
DROP FUNCTION brains_storage_used();
DO $$ BEGIN
  EXECUTE format('GRANT TEMPORARY ON DATABASE %I TO PUBLIC', current_database());
END $$;
DROP TABLE support_requests, announcements, tips, invitations, app_settings;
""")
    for table in (*CONTENT, "projects", "project_members"):
        op.execute(
            f"DROP POLICY viewer_access ON {table}; REVOKE ALL ON {table} FROM brains_viewer"
        )
    op.execute("""
REVOKE ALL ON institutions, rule_packs, rule_pack_rules FROM brains_viewer;
REVOKE USAGE ON SCHEMA public FROM brains_viewer;
""")
