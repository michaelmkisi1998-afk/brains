"""Finished missions: what the researcher confirmed after its checks passed"""

from alembic import op

revision = "0013"
down_revision = "0012"


def upgrade() -> None:
    op.execute("""
CREATE TABLE missions (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_missions_project_id REFERENCES projects ON DELETE CASCADE,
  document_id uuid NOT NULL,
  export_id uuid NOT NULL,
  confirmed_by uuid NOT NULL CONSTRAINT fk_missions_confirmed_by REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT fk_missions_document_id FOREIGN KEY (project_id, document_id)
    REFERENCES documents (project_id, id) ON DELETE CASCADE,
  CONSTRAINT fk_missions_export_id FOREIGN KEY (project_id, export_id)
    REFERENCES export_packages (project_id, id) ON DELETE CASCADE
);
CREATE UNIQUE INDEX uq_missions_project_id_id ON missions (project_id, id);
CREATE UNIQUE INDEX uq_missions_1 ON missions (project_id, document_id);
CREATE INDEX ix_missions_q1 ON missions (confirmed_by);

-- Add only. A rank counts these rows, so nobody may change or remove one.
GRANT SELECT, INSERT ON missions TO brains_app;
GRANT SELECT, DELETE ON missions TO brains_privacy;
GRANT SELECT ON missions TO brains_viewer;

ALTER TABLE missions ENABLE ROW LEVEL SECURITY;
CREATE POLICY app_access ON missions TO brains_app
  USING (project_id = (SELECT brains_project()))
  WITH CHECK (project_id = (SELECT brains_project())
    AND confirmed_by = (SELECT brains_user()));
-- A rank counts a person's own missions in every project.
CREATE POLICY own_access ON missions FOR SELECT TO brains_app
  USING (confirmed_by = (SELECT brains_user()));
CREATE POLICY privacy_access ON missions TO brains_privacy USING (true);
CREATE POLICY viewer_access ON missions FOR SELECT TO brains_viewer
  USING (project_id = (SELECT brains_project()));
""")


def downgrade() -> None:
    op.execute("DROP TABLE missions")
