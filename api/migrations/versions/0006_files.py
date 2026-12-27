"""Stored files, with row security, and the rule that a finished one cannot change"""

from alembic import op

revision = "0006"
down_revision = "0005"


def upgrade() -> None:
    op.execute("""
-- Refuses changes to a row that has reached a final status.
-- Arguments: status column (or *), final values, columns that may still change.
CREATE FUNCTION brains_freeze() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
  allowed text[] := string_to_array(TG_ARGV[2], ',') || ARRAY['updated_at', 'row_version'];
BEGIN
  IF session_user = 'brains_privacy' OR (TG_ARGV[0] <> '*'
     AND NOT (to_jsonb(OLD) ->> TG_ARGV[0]) = ANY (string_to_array(TG_ARGV[1], ','))) THEN
    RETURN CASE TG_OP WHEN 'DELETE' THEN OLD ELSE NEW END;
  END IF;
  IF TG_OP = 'DELETE' OR (to_jsonb(OLD) - allowed) IS DISTINCT FROM (to_jsonb(NEW) - allowed) THEN
    RAISE EXCEPTION '% row % is final and cannot change', TG_TABLE_NAME, OLD.id
      USING ERRCODE = 'BR001';
  END IF;
  RETURN NEW;
END $$;

-- The bytes are in the file store, and this row describes them.
CREATE TABLE files (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL CONSTRAINT fk_files_project_id REFERENCES projects ON DELETE CASCADE,
  kind text NOT NULL CONSTRAINT ck_files_kind CHECK (kind IN (
    'upload', 'original', 'dataset', 'script', 'run_folder', 'run_output', 'media', 'transcript',
    'export', 'report')),
  storage_key text NOT NULL,
  original_name text,
  media_type text NOT NULL,
  bytes bigint NOT NULL CONSTRAINT ck_files_bytes CHECK (bytes >= 0),
  sha256 bytea NOT NULL CONSTRAINT ck_files_sha256 CHECK (length(sha256) = 32),
  sensitivity text NOT NULL DEFAULT 'project'
    CONSTRAINT ck_files_sensitivity CHECK (sensitivity IN ('project', 'sensitive')),
  status text NOT NULL DEFAULT 'waiting' CONSTRAINT ck_files_status
    CHECK (status IN ('waiting', 'scanning', 'clean', 'rejected', 'purged')),
  reject_reason text,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_files_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  CONSTRAINT ck_files_reason CHECK (status <> 'rejected' OR reject_reason IS NOT NULL),
  -- The key is frozen too, so a refused file can never be called clean later.
  CONSTRAINT ck_files_clean_place CHECK (status <> 'clean' OR storage_key NOT LIKE 'waiting/%')
);
CREATE UNIQUE INDEX uq_files_project_id_id ON files (project_id, id);
CREATE UNIQUE INDEX uq_files_storage_key ON files (storage_key);
-- A refused, abandoned or deleted file may be sent again.
CREATE UNIQUE INDEX uq_files_p1 ON files (project_id, kind, sha256)
  WHERE status IN ('waiting', 'scanning', 'clean');

CREATE TRIGGER t0_freeze BEFORE UPDATE OR DELETE ON files FOR EACH ROW
  EXECUTE FUNCTION brains_freeze('status', 'clean,rejected,purged', 'status,reject_reason');
CREATE TRIGGER t1_touch BEFORE UPDATE ON files
  FOR EACH ROW EXECUTE FUNCTION brains_touch();

GRANT SELECT, INSERT, UPDATE ON files TO brains_app;
GRANT SELECT, UPDATE, DELETE ON files TO brains_privacy;

ALTER TABLE files ENABLE ROW LEVEL SECURITY;
CREATE POLICY app_access ON files TO brains_app
  USING (project_id = (SELECT brains_project()))
  WITH CHECK (project_id = (SELECT brains_project()));
CREATE POLICY privacy_access ON files TO brains_privacy USING (true) WITH CHECK (true);
""")


def downgrade() -> None:
    op.execute("DROP TABLE files; DROP FUNCTION brains_freeze()")
