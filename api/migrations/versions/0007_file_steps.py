"""A file can only move forward: a refused one never becomes clean, and a clean one never changes"""

from alembic import op

revision = "0007"
down_revision = "0006"


def upgrade() -> None:
    op.execute("""
CREATE FUNCTION brains_file_steps() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.status <> NEW.status AND (OLD.status, NEW.status) NOT IN (
    ('waiting', 'scanning'), ('waiting', 'rejected'), ('scanning', 'clean'),
    ('scanning', 'rejected'), ('clean', 'purged')) THEN
    RAISE EXCEPTION 'files row % cannot go from % to %', OLD.id, OLD.status, NEW.status
      USING ERRCODE = 'BR001';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER t0_steps BEFORE UPDATE ON files
  FOR EACH ROW EXECUTE FUNCTION brains_file_steps();

-- A clean original can only point at its own place, never at another project's file.
ALTER TABLE files DROP CONSTRAINT ck_files_clean_place, ADD CONSTRAINT ck_files_clean_place CHECK (
  status <> 'clean' OR (storage_key NOT LIKE 'waiting/%'
    AND (kind <> 'original' OR storage_key = 'files/' || project_id || '/' || id)));
""")


def downgrade() -> None:
    op.execute("""
DROP TRIGGER t0_steps ON files;
DROP FUNCTION brains_file_steps();
ALTER TABLE files DROP CONSTRAINT ck_files_clean_place,
  ADD CONSTRAINT ck_files_clean_place CHECK (status <> 'clean' OR storage_key NOT LIKE 'waiting/%');
""")
