"""University rules with their sources, and a project's school and own rules"""

from alembic import op

revision = "0009"
down_revision = "0008"


def upgrade() -> None:
    op.execute("""
CREATE TABLE institutions (
  id uuid PRIMARY KEY,
  name text NOT NULL,
  short_name text NOT NULL,
  country text NOT NULL DEFAULT 'TZ',
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_institutions_name ON institutions (name);
CREATE UNIQUE INDEX uq_institutions_short_name ON institutions (country, short_name);

-- A dated set of rules. No school means it is the common pack. A new version is a new row, and
-- the old one stays, because older projects still follow it.
CREATE TABLE rule_packs (
  id uuid PRIMARY KEY,
  institution_id uuid CONSTRAINT fk_rule_packs_institution_id REFERENCES institutions,
  version text NOT NULL,
  status text NOT NULL DEFAULT 'draft'
    CONSTRAINT ck_rule_packs_status CHECK (status IN ('draft', 'active', 'retired')),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_rule_packs_p1 ON rule_packs
  (coalesce(institution_id, '00000000-0000-0000-0000-000000000000'::uuid))
  WHERE status = 'active';
CREATE UNIQUE INDEX uq_rule_packs_version ON rule_packs
  (coalesce(institution_id, '00000000-0000-0000-0000-000000000000'::uuid), version);
CREATE INDEX ix_rule_packs_institution_id ON rule_packs (institution_id);

CREATE TABLE rule_pack_rules (
  id uuid PRIMARY KEY,
  rule_pack_id uuid NOT NULL CONSTRAINT fk_rule_pack_rules_rule_pack_id
    REFERENCES rule_packs ON DELETE CASCADE,
  category text NOT NULL CONSTRAINT ck_rule_pack_rules_category CHECK (category IN (
    'format', 'length', 'structure', 'mark_sheet', 'similarity', 'viva', 'manuscript')),
  rule_key text NOT NULL,
  applies_to text NOT NULL DEFAULT 'all' CONSTRAINT ck_rule_pack_rules_applies_to CHECK (
    applies_to IN ('all', 'proposal', 'dissertation', 'undergraduate', 'masters', 'phd')),
  value jsonb NOT NULL,
  source_url text,
  source_page text,
  source_words text,
  document_year smallint,
  checked_on date NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_rule_pack_rules_1 ON rule_pack_rules (rule_pack_id, rule_key, applies_to);

-- A researcher's own value for one rule.
CREATE TABLE project_rule_overrides (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_project_rule_overrides_project_id REFERENCES projects ON DELETE CASCADE,
  rule_key text NOT NULL,
  applies_to text NOT NULL DEFAULT 'all' CONSTRAINT ck_project_rule_overrides_applies_to
    CHECK (applies_to IN ('all', 'proposal', 'dissertation')),
  value jsonb NOT NULL,
  reason text,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_project_rule_overrides_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_project_rule_overrides_project_id_id
  ON project_rule_overrides (project_id, id);
CREATE UNIQUE INDEX uq_project_rule_overrides_1 ON project_rule_overrides 
  (project_id, rule_key, applies_to);
CREATE TRIGGER t1_touch BEFORE UPDATE ON project_rule_overrides
  FOR EACH ROW EXECUTE FUNCTION brains_touch();

ALTER TABLE project_settings ADD COLUMN institution_id uuid
  CONSTRAINT fk_project_settings_institution_id REFERENCES institutions;
CREATE INDEX ix_project_settings_institution_id ON project_settings (institution_id);
-- The project follows the rules that were in force at this moment, until the researcher
-- accepts newer ones.
ALTER TABLE project_settings ADD COLUMN rules_as_of timestamptz NOT NULL DEFAULT now();

GRANT SELECT ON institutions, rule_packs, rule_pack_rules TO brains_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON project_rule_overrides TO brains_app;
GRANT SELECT, DELETE ON project_rule_overrides TO brains_privacy;
ALTER TABLE project_rule_overrides ENABLE ROW LEVEL SECURITY;
CREATE POLICY app_access ON project_rule_overrides TO brains_app
  USING (project_id = (SELECT brains_project()))
  WITH CHECK (project_id = (SELECT brains_project()));
CREATE POLICY privacy_access ON project_rule_overrides TO brains_privacy
  USING (true) WITH CHECK (true);
""")


def downgrade() -> None:
    op.execute("""
ALTER TABLE project_settings DROP COLUMN rules_as_of, DROP COLUMN institution_id;
DROP TABLE project_rule_overrides, rule_pack_rules, rule_packs, institutions;
""")
