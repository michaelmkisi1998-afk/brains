"""Exports of field records, and the study of an operator for HQ"""

from alembic import op

revision = "0022"
down_revision = "0021"

KINDS = "'document', 'response_table', 'dataset', 'instrument', 'verification', 'project_data'"
SAME = "status IN ('waiting', 'scanning', 'clean')"


def _kinds(allowed: str) -> str:
    return f"""
ALTER TABLE export_packages DROP CONSTRAINT ck_export_packages_kind,
  ADD CONSTRAINT ck_export_packages_kind CHECK (kind IN ({allowed}));
"""


def _one_of_each(other: str) -> str:
    return f"""
DROP INDEX uq_files_p1;
CREATE UNIQUE INDEX uq_files_p1 ON files (project_id, kind, sha256) WHERE {SAME} AND {other};
"""


def upgrade() -> None:
    op.execute(_kinds(f"{KINDS}, 'records'"))
    # Two exports can hold the same bytes, and only one of them may be closed to the owner's look.
    # A Word or PDF export is still kept once, because its ID is made from its content.
    op.execute(_one_of_each("kind NOT IN ('field', 'export')"))
    op.execute("""
-- Row security hides operators until a study is chosen, and HQ starts from the account. This tells
-- the owner's look which study an operator belongs to, and nothing else about either.
CREATE FUNCTION brains_studies_of(accounts uuid[]) RETURNS TABLE (user_id uuid, project_id uuid)
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
  SELECT e.user_id, e.project_id FROM public.enumerators e WHERE e.user_id = ANY (accounts) $$;
REVOKE ALL ON FUNCTION brains_studies_of(uuid[]) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION brains_studies_of(uuid[]) TO brains_viewer;
""")


def downgrade() -> None:
    op.execute("""
DROP FUNCTION brains_studies_of(uuid[]);
DELETE FROM export_packages WHERE kind = 'records';
ALTER TABLE files DISABLE TRIGGER t0_freeze;
DELETE FROM files WHERE kind = 'export' AND media_type IN ('application/zip',
  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');
ALTER TABLE files ENABLE TRIGGER t0_freeze;
""")
    op.execute(_one_of_each("kind <> 'field'"))
    op.execute(_kinds(KINDS))
