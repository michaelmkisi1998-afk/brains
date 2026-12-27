"""Projects, their members and their settings, with row security"""

from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    op.execute("""
CREATE TABLE projects (
  id uuid PRIMARY KEY,
  title text NOT NULL CONSTRAINT ck_projects_title CHECK (length(btrim(title)) BETWEEN 1 AND 500),
  research_area text,
  starting_point text NOT NULL CONSTRAINT ck_projects_starting_point CHECK (starting_point IN (
    'topic', 'chapter_1', 'chapter_2', 'chapter_3', 'instrument', 'fieldwork', 'data_cleaning',
    'quantitative', 'qualitative', 'chapter_4', 'chapter_5', 'assembly')),
  status text NOT NULL DEFAULT 'active' CONSTRAINT ck_projects_status
    CHECK (status IN ('active', 'archived', 'deleted')),
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_projects_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);

-- Who may enter a project, and in what role.
CREATE TABLE project_members (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_project_members_project_id REFERENCES projects ON DELETE CASCADE,
  user_id uuid NOT NULL CONSTRAINT fk_project_members_user_id REFERENCES users,
  role text NOT NULL CONSTRAINT ck_project_members_role
    CHECK (role IN ('owner', 'member', 'enumerator')),
  revoked_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_project_members_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_project_members_project_id_id ON project_members (project_id, id);
CREATE UNIQUE INDEX uq_project_members_1 ON project_members (project_id, user_id);
CREATE INDEX ix_project_members_q1 ON project_members (user_id);
CREATE UNIQUE INDEX uq_project_members_p1 ON project_members (project_id)
  WHERE role = 'owner' AND revoked_at IS NULL;

CREATE TABLE project_settings (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_project_settings_project_id REFERENCES projects ON DELETE CASCADE,
  qualification_level text CONSTRAINT ck_project_settings_qualification_level CHECK (
    qualification_level IN
    ('certificate', 'diploma', 'undergraduate', 'masters', 'phd', 'independent')),
  language text NOT NULL DEFAULT 'en'
    CONSTRAINT ck_project_settings_language CHECK (language IN ('en', 'sw')),
  citation_style text NOT NULL DEFAULT 'apa'
    CONSTRAINT ck_project_settings_citation_style CHECK (citation_style IN ('apa', 'vancouver')),
  chapter_layout text NOT NULL DEFAULT 'five'
    CONSTRAINT ck_project_settings_chapter_layout CHECK (chapter_layout IN ('five', 'six')),
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_project_settings_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_project_settings_project_id_id ON project_settings (project_id, id);
CREATE UNIQUE INDEX uq_project_settings_1 ON project_settings (project_id);

CREATE TRIGGER t1_touch BEFORE UPDATE ON projects
  FOR EACH ROW EXECUTE FUNCTION brains_touch();
CREATE TRIGGER t1_touch BEFORE UPDATE ON project_members
  FOR EACH ROW EXECUTE FUNCTION brains_touch();
CREATE TRIGGER t1_touch BEFORE UPDATE ON project_settings
  FOR EACH ROW EXECUTE FUNCTION brains_touch();

GRANT SELECT, INSERT, UPDATE ON projects, project_members, project_settings TO brains_app;
GRANT SELECT, DELETE ON projects, project_members, project_settings TO brains_privacy;

ALTER TABLE projects ENABLE ROW LEVEL SECURITY;
CREATE POLICY app_access ON projects TO brains_app
  USING (id = (SELECT brains_project()) OR EXISTS (
    SELECT 1 FROM project_members m WHERE m.project_id = projects.id
      AND m.user_id = (SELECT brains_user()) AND m.revoked_at IS NULL))
  WITH CHECK (id = (SELECT brains_project()));
CREATE POLICY privacy_access ON projects TO brains_privacy USING (true) WITH CHECK (true);

ALTER TABLE project_members ENABLE ROW LEVEL SECURITY;
CREATE POLICY app_access ON project_members TO brains_app
  USING (project_id = (SELECT brains_project()) OR user_id = (SELECT brains_user()))
  WITH CHECK (project_id = (SELECT brains_project()));
CREATE POLICY privacy_access ON project_members TO brains_privacy USING (true) WITH CHECK (true);

ALTER TABLE project_settings ENABLE ROW LEVEL SECURITY;
CREATE POLICY app_access ON project_settings TO brains_app
  USING (project_id = (SELECT brains_project()))
  WITH CHECK (project_id = (SELECT brains_project()));
CREATE POLICY privacy_access ON project_settings TO brains_privacy USING (true) WITH CHECK (true);
""")


def downgrade() -> None:
    op.execute("DROP TABLE project_settings, project_members, projects")
