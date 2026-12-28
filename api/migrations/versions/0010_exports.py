"""Finished files made from a saved document, with the page rules they were checked against"""

from alembic import op

revision = "0010"
down_revision = "0009"


def upgrade() -> None:
    op.execute("""
CREATE TABLE export_packages (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_export_packages_project_id REFERENCES projects ON DELETE CASCADE,
  kind text NOT NULL CONSTRAINT ck_export_packages_kind CHECK (kind IN (
    'document', 'response_table', 'dataset', 'instrument', 'verification', 'project_data')),
  document_version_id uuid,
  options jsonb NOT NULL DEFAULT '{}',
  status text NOT NULL DEFAULT 'preparing' CONSTRAINT ck_export_packages_status
    CHECK (status IN ('preparing', 'preview', 'confirmed', 'ready', 'failed')),
  error text,
  rule_check jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_export_packages_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  CONSTRAINT ck_export_packages_document
    CHECK (kind <> 'document' OR document_version_id IS NOT NULL),
  CONSTRAINT ck_export_packages_checked
    CHECK (kind <> 'document' OR status <> 'ready' OR rule_check IS NOT NULL),
  CONSTRAINT ck_export_packages_error CHECK (status <> 'failed' OR error IS NOT NULL)
);
CREATE UNIQUE INDEX uq_export_packages_project_id_id ON export_packages (project_id, id);
CREATE INDEX ix_export_packages_q1 ON export_packages (project_id, document_version_id);
ALTER TABLE export_packages ADD CONSTRAINT fk_export_packages_document_version_id
  FOREIGN KEY (project_id, document_version_id) REFERENCES document_versions (project_id, id)
  ON DELETE CASCADE;

-- One item in a package, including items that are missing.
CREATE TABLE export_artifacts (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_export_artifacts_project_id REFERENCES projects ON DELETE CASCADE,
  package_id uuid NOT NULL,
  path text NOT NULL,
  file_id uuid,
  sha256 bytea,
  status text NOT NULL CONSTRAINT ck_export_artifacts_status
    CHECK (status IN ('included', 'missing', 'left_out')),
  is_sensitive boolean NOT NULL DEFAULT false,
  note text,
  created_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT ck_export_artifacts_included
    CHECK (status <> 'included' OR (file_id IS NOT NULL AND sha256 IS NOT NULL))
);
CREATE UNIQUE INDEX uq_export_artifacts_project_id_id ON export_artifacts (project_id, id);
CREATE UNIQUE INDEX uq_export_artifacts_1 ON export_artifacts (project_id, package_id, path);
ALTER TABLE export_artifacts ADD CONSTRAINT fk_export_artifacts_package_id
  FOREIGN KEY (project_id, package_id) REFERENCES export_packages (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE export_artifacts ADD CONSTRAINT fk_export_artifacts_file_id
  FOREIGN KEY (project_id, file_id) REFERENCES files (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;

-- Pictures and exports, like originals, can only point at their own place in the store.
ALTER TABLE files DROP CONSTRAINT ck_files_clean_place, ADD CONSTRAINT ck_files_clean_place CHECK (
  status <> 'clean' OR (storage_key NOT LIKE 'waiting/%'
    AND (kind NOT IN ('original', 'media', 'export')
      OR storage_key = 'files/' || project_id || '/' || id)));

-- Saving a version points each section to its copy. The text is the same, so someone who is
-- typing in it must not be told that it was changed somewhere else.
DROP TRIGGER t1_touch ON document_sections;
CREATE TRIGGER t1_touch BEFORE UPDATE ON document_sections FOR EACH ROW
  WHEN (to_jsonb(OLD) - 'current_version_id' IS DISTINCT FROM to_jsonb(NEW) - 'current_version_id')
  EXECUTE FUNCTION brains_touch();

-- A finished export is a record of what was handed over, so it never changes.
CREATE TRIGGER t0_freeze BEFORE UPDATE ON export_packages FOR EACH ROW
  EXECUTE FUNCTION brains_freeze('status', 'ready,failed', '');
CREATE TRIGGER t1_touch BEFORE UPDATE ON export_packages
  FOR EACH ROW EXECUTE FUNCTION brains_touch();

GRANT SELECT, INSERT, UPDATE ON export_packages TO brains_app;
GRANT SELECT, INSERT ON export_artifacts TO brains_app;
GRANT SELECT, UPDATE, DELETE ON export_packages, export_artifacts TO brains_privacy;

ALTER TABLE export_packages ENABLE ROW LEVEL SECURITY;
CREATE POLICY app_access ON export_packages TO brains_app
  USING (project_id = (SELECT brains_project()))
  WITH CHECK (project_id = (SELECT brains_project()));
CREATE POLICY privacy_access ON export_packages TO brains_privacy
  USING (true) WITH CHECK (true);
ALTER TABLE export_artifacts ENABLE ROW LEVEL SECURITY;
CREATE POLICY app_access ON export_artifacts TO brains_app
  USING (project_id = (SELECT brains_project()))
  WITH CHECK (project_id = (SELECT brains_project()));
CREATE POLICY privacy_access ON export_artifacts TO brains_privacy
  USING (true) WITH CHECK (true);
""")


def downgrade() -> None:
    op.execute("""
DROP TABLE export_artifacts, export_packages;
DROP TRIGGER t1_touch ON document_sections;
CREATE TRIGGER t1_touch BEFORE UPDATE ON document_sections
  FOR EACH ROW EXECUTE FUNCTION brains_touch();
ALTER TABLE files DROP CONSTRAINT ck_files_clean_place, ADD CONSTRAINT ck_files_clean_place CHECK (
  status <> 'clean' OR (storage_key NOT LIKE 'waiting/%'
    AND (kind <> 'original' OR storage_key = 'files/' || project_id || '/' || id)));
""")
