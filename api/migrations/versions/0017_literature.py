"""References and claims, sample sizes and the analysis plan"""

from alembic import op

revision = "0017"
down_revision = "0016"

CHANGING = (
    "reference_items",
    "reference_objectives",
    "analysis_plans",
    "analysis_plan_steps",
    "plan_step_variables",
)
ONLY_ADDED = (
    "reference_checks",
    "source_passages",
    "citations",
    "claim_checks",
    "sample_size_calculations",
    "analysis_plan_changes",
)
TABLES = (*CHANGING, *ONLY_ADDED)
FROZEN = "FOR EACH ROW EXECUTE FUNCTION brains_freeze('*', '', '')"


def upgrade() -> None:
    op.execute("""
-- What the researcher asked a draft to keep in mind. Jobs hold only IDs.
ALTER TABLE solution_proposals ADD COLUMN asked text;

-- One source in the reference library.
CREATE TABLE reference_items (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_reference_items_project_id REFERENCES projects ON DELETE CASCADE,
  item_type text NOT NULL
    CONSTRAINT ck_reference_items_item_type
    CHECK (item_type IN (
      'article', 'book', 'chapter', 'thesis', 'report', 'web', 'conference', 'dataset',
      'other')),
  title text NOT NULL,
  authors jsonb NOT NULL DEFAULT '[]',
  year smallint CONSTRAINT ck_reference_items_year CHECK (year between 1000 and 2200),
  container_title text,
  doi text,
  url text,
  csl jsonb NOT NULL DEFAULT '{}',
  region text
    CONSTRAINT ck_reference_items_region
    CHECK (region IN ('global', 'africa', 'east_africa', 'tanzania')),
  verification text NOT NULL DEFAULT 'unverified'
    CONSTRAINT ck_reference_items_verification
    CHECK (verification IN ('verified', 'different', 'not_found', 'user_provided', 'unverified')),
  access_level text NOT NULL DEFAULT 'metadata'
    CONSTRAINT ck_reference_items_access_level
    CHECK (access_level IN ('metadata', 'abstract', 'full_text')),
  file_id uuid,
  removed_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_reference_items_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  CONSTRAINT ck_reference_items_rule_1 CHECK (doi = lower(doi))
);
CREATE UNIQUE INDEX uq_reference_items_project_id_id ON reference_items (project_id, id);
CREATE INDEX ix_reference_items_file_id ON reference_items (file_id);
CREATE UNIQUE INDEX uq_reference_items_p1
  ON reference_items (project_id, doi) WHERE doi is not null and removed_at is null;

-- Proof of each lookup with an outside provider.
CREATE TABLE reference_checks (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_reference_checks_project_id REFERENCES projects ON DELETE CASCADE,
  reference_id uuid NOT NULL,
  provider text NOT NULL
    CONSTRAINT ck_reference_checks_provider
    CHECK (provider IN ('openalex', 'crossref', 'semantic_scholar', 'unpaywall', 'doaj')),
  query text NOT NULL,
  provider_record_id text,
  answer text NOT NULL
    CONSTRAINT ck_reference_checks_answer
    CHECK (answer IN ('matched', 'different', 'not_found', 'no_answer')),
  retrieved_at timestamptz NOT NULL,
  response jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_reference_checks_created_by REFERENCES users
);
CREATE UNIQUE INDEX uq_reference_checks_project_id_id ON reference_checks (project_id, id);
CREATE INDEX ix_reference_checks_reference_id ON reference_checks (reference_id);

-- Which objective a source supports.
CREATE TABLE reference_objectives (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_reference_objectives_project_id REFERENCES projects ON DELETE CASCADE,
  reference_id uuid NOT NULL,
  objective_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_reference_objectives_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_reference_objectives_project_id_id
  ON reference_objectives (project_id, id);
CREATE UNIQUE INDEX uq_reference_objectives_1
  ON reference_objectives (reference_id, objective_id);
CREATE INDEX ix_reference_objectives_objective_id ON reference_objectives (objective_id);

-- The exact passage read from a source.
CREATE TABLE source_passages (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_source_passages_project_id REFERENCES projects ON DELETE CASCADE,
  reference_id uuid NOT NULL,
  passage text NOT NULL,
  page text,
  read_from text NOT NULL
    CONSTRAINT ck_source_passages_read_from
    CHECK (read_from IN ('abstract', 'full_text')),
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_source_passages_created_by REFERENCES users
);
CREATE UNIQUE INDEX uq_source_passages_project_id_id ON source_passages (project_id, id);
CREATE INDEX ix_source_passages_reference_id ON source_passages (reference_id);

-- A place in the text that cites a source.
CREATE TABLE citations (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_citations_project_id REFERENCES projects ON DELETE CASCADE,
  section_version_id uuid NOT NULL,
  node_id text NOT NULL,
  reference_id uuid NOT NULL,
  locator text,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_citations_created_by REFERENCES users
);
CREATE UNIQUE INDEX uq_citations_project_id_id ON citations (project_id, id);
CREATE UNIQUE INDEX uq_citations_1 ON citations (section_version_id, node_id, reference_id);
CREATE INDEX ix_citations_reference_id ON citations (reference_id);

-- Whether the source really supports the claim.
CREATE TABLE claim_checks (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_claim_checks_project_id REFERENCES projects ON DELETE CASCADE,
  citation_id uuid NOT NULL,
  claim_text text NOT NULL,
  passage_id uuid,
  file_id uuid,
  verdict text NOT NULL
    CONSTRAINT ck_claim_checks_verdict
    CHECK (verdict IN ('supported', 'partly_supported', 'not_supported', 'no_full_text')),
  explanation text,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_claim_checks_created_by REFERENCES users,
  CONSTRAINT ck_claim_checks_rule_1
    CHECK (verdict not in ('supported','partly_supported') or passage_id is not null)
);
CREATE UNIQUE INDEX uq_claim_checks_project_id_id ON claim_checks (project_id, id);
CREATE INDEX ix_claim_checks_citation_id ON claim_checks (citation_id);
CREATE INDEX ix_claim_checks_passage_id ON claim_checks (passage_id);
CREATE INDEX ix_claim_checks_file_id ON claim_checks (file_id);

-- One sample size calculation with every input.
CREATE TABLE sample_size_calculations (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_sample_size_calculations_project_id REFERENCES projects ON DELETE CASCADE,
  method text NOT NULL
    CONSTRAINT ck_sample_size_calculations_method
    CHECK (method IN (
      'one_proportion', 'one_mean', 'two_proportions', 'two_means', 'case_control',
      'cohort', 'survival', 'qualitative_saturation')),
  inputs jsonb NOT NULL,
  formula text NOT NULL,
  adjustments jsonb NOT NULL DEFAULT '{}',
  expected_value_source text NOT NULL,
  reference_id uuid,
  result_n integer NOT NULL CONSTRAINT ck_sample_size_calculations_result_n CHECK (result_n > 0),
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_sample_size_calculations_created_by REFERENCES users
);
CREATE UNIQUE INDEX uq_sample_size_calculations_project_id_id
  ON sample_size_calculations (project_id, id);
CREATE INDEX ix_sample_size_calculations_reference_id ON sample_size_calculations (reference_id);

-- A version of the analysis plan. Locked plans cannot change.
CREATE TABLE analysis_plans (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_analysis_plans_project_id REFERENCES projects ON DELETE CASCADE,
  number integer NOT NULL CONSTRAINT ck_analysis_plans_number CHECK (number > 0),
  status text NOT NULL DEFAULT 'draft'
    CONSTRAINT ck_analysis_plans_status
    CHECK (status IN ('draft', 'locked')),
  previous_plan_id uuid,
  made_after_data boolean NOT NULL DEFAULT false,
  significance_level numeric(4,3) NOT NULL DEFAULT 0.05
    CONSTRAINT ck_analysis_plans_significance_level
    CHECK (significance_level > 0 and significance_level < 1),
  primary_outcome_id uuid,
  subgroups jsonb NOT NULL DEFAULT '[]',
  missing_data_approach text,
  plan_sha256 bytea,
  locked_by uuid CONSTRAINT fk_analysis_plans_locked_by REFERENCES users,
  locked_at timestamptz,
  superseded_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_analysis_plans_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  CONSTRAINT ck_analysis_plans_rule_1
    CHECK ((status = 'locked')
      = (locked_at is not null and locked_by is not null and plan_sha256 is not null))
);
CREATE UNIQUE INDEX uq_analysis_plans_project_id_id ON analysis_plans (project_id, id);
CREATE UNIQUE INDEX uq_analysis_plans_1 ON analysis_plans (project_id, number);
CREATE INDEX ix_analysis_plans_previous_plan_id ON analysis_plans (previous_plan_id);
CREATE INDEX ix_analysis_plans_primary_outcome_id ON analysis_plans (primary_outcome_id);
CREATE UNIQUE INDEX uq_analysis_plans_p1
  ON analysis_plans (project_id) WHERE status = 'locked' and superseded_at is null;

-- One planned analysis for an objective.
CREATE TABLE analysis_plan_steps (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_analysis_plan_steps_project_id REFERENCES projects ON DELETE CASCADE,
  plan_id uuid NOT NULL,
  position integer NOT NULL,
  objective_id uuid NOT NULL,
  question_id uuid,
  hypothesis_id uuid,
  method text NOT NULL,
  backup_method text,
  assumptions jsonb NOT NULL DEFAULT '[]',
  params jsonb NOT NULL DEFAULT '{}',
  rationale text NOT NULL,
  is_exploratory boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_analysis_plan_steps_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_analysis_plan_steps_project_id_id ON analysis_plan_steps (project_id, id);
CREATE UNIQUE INDEX uq_analysis_plan_steps_1 ON analysis_plan_steps (plan_id, position);
CREATE INDEX ix_analysis_plan_steps_objective_id ON analysis_plan_steps (objective_id);
CREATE INDEX ix_analysis_plan_steps_question_id ON analysis_plan_steps (question_id);
CREATE INDEX ix_analysis_plan_steps_hypothesis_id ON analysis_plan_steps (hypothesis_id);

-- Variables used by a step.
CREATE TABLE plan_step_variables (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_plan_step_variables_project_id REFERENCES projects ON DELETE CASCADE,
  plan_id uuid NOT NULL,
  step_id uuid NOT NULL,
  variable_id uuid NOT NULL,
  role text NOT NULL
    CONSTRAINT ck_plan_step_variables_role
    CHECK (role IN ('outcome', 'exposure', 'covariate', 'group', 'time', 'event')),
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_plan_step_variables_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_plan_step_variables_project_id_id ON plan_step_variables (project_id, id);
CREATE UNIQUE INDEX uq_plan_step_variables_1 ON plan_step_variables (step_id, variable_id, role);
CREATE INDEX ix_plan_step_variables_plan_id ON plan_step_variables (plan_id);
CREATE INDEX ix_plan_step_variables_variable_id ON plan_step_variables (variable_id);

-- Why a locked plan was replaced.
CREATE TABLE analysis_plan_changes (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_analysis_plan_changes_project_id REFERENCES projects ON DELETE CASCADE,
  from_plan_id uuid NOT NULL,
  to_plan_id uuid NOT NULL,
  reason text NOT NULL
    CONSTRAINT ck_analysis_plan_changes_reason
    CHECK (length(btrim(reason)) > 0),
  data_already_seen boolean NOT NULL,
  changes jsonb NOT NULL,
  proposal_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_analysis_plan_changes_created_by REFERENCES users,
  CONSTRAINT ck_analysis_plan_changes_rule_1 CHECK (from_plan_id <> to_plan_id)
);
CREATE UNIQUE INDEX uq_analysis_plan_changes_project_id_id
  ON analysis_plan_changes (project_id, id);
CREATE UNIQUE INDEX uq_analysis_plan_changes_1 ON analysis_plan_changes (to_plan_id);
CREATE INDEX ix_analysis_plan_changes_from_plan_id ON analysis_plan_changes (from_plan_id);
CREATE INDEX ix_analysis_plan_changes_proposal_id ON analysis_plan_changes (proposal_id);

ALTER TABLE reference_items ADD CONSTRAINT fk_reference_items_file_id
  FOREIGN KEY (project_id, file_id) REFERENCES files (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE reference_checks ADD CONSTRAINT fk_reference_checks_reference_id
  FOREIGN KEY (project_id, reference_id) REFERENCES reference_items (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE reference_objectives ADD CONSTRAINT fk_reference_objectives_reference_id
  FOREIGN KEY (project_id, reference_id) REFERENCES reference_items (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE reference_objectives ADD CONSTRAINT fk_reference_objectives_objective_id
  FOREIGN KEY (project_id, objective_id) REFERENCES research_objectives (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE source_passages ADD CONSTRAINT fk_source_passages_reference_id
  FOREIGN KEY (project_id, reference_id) REFERENCES reference_items (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE citations ADD CONSTRAINT fk_citations_section_version_id
  FOREIGN KEY (project_id, section_version_id) REFERENCES section_versions (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE citations ADD CONSTRAINT fk_citations_reference_id
  FOREIGN KEY (project_id, reference_id) REFERENCES reference_items (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE claim_checks ADD CONSTRAINT fk_claim_checks_citation_id
  FOREIGN KEY (project_id, citation_id) REFERENCES citations (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE claim_checks ADD CONSTRAINT fk_claim_checks_passage_id
  FOREIGN KEY (project_id, passage_id) REFERENCES source_passages (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE claim_checks ADD CONSTRAINT fk_claim_checks_file_id
  FOREIGN KEY (project_id, file_id) REFERENCES files (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE sample_size_calculations ADD CONSTRAINT fk_sample_size_calculations_reference_id
  FOREIGN KEY (project_id, reference_id) REFERENCES reference_items (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE analysis_plans ADD CONSTRAINT fk_analysis_plans_previous_plan_id
  FOREIGN KEY (project_id, previous_plan_id) REFERENCES analysis_plans (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE analysis_plans ADD CONSTRAINT fk_analysis_plans_primary_outcome_id
  FOREIGN KEY (project_id, primary_outcome_id) REFERENCES research_variables (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE analysis_plan_steps ADD CONSTRAINT fk_analysis_plan_steps_plan_id
  FOREIGN KEY (project_id, plan_id) REFERENCES analysis_plans (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE analysis_plan_steps ADD CONSTRAINT fk_analysis_plan_steps_objective_id
  FOREIGN KEY (project_id, objective_id) REFERENCES research_objectives (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE analysis_plan_steps ADD CONSTRAINT fk_analysis_plan_steps_question_id
  FOREIGN KEY (project_id, question_id) REFERENCES research_questions (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE analysis_plan_steps ADD CONSTRAINT fk_analysis_plan_steps_hypothesis_id
  FOREIGN KEY (project_id, hypothesis_id) REFERENCES hypotheses (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE plan_step_variables ADD CONSTRAINT fk_plan_step_variables_plan_id
  FOREIGN KEY (project_id, plan_id) REFERENCES analysis_plans (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE plan_step_variables ADD CONSTRAINT fk_plan_step_variables_step_id
  FOREIGN KEY (project_id, step_id) REFERENCES analysis_plan_steps (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE plan_step_variables ADD CONSTRAINT fk_plan_step_variables_variable_id
  FOREIGN KEY (project_id, variable_id) REFERENCES research_variables (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE analysis_plan_changes ADD CONSTRAINT fk_analysis_plan_changes_from_plan_id
  FOREIGN KEY (project_id, from_plan_id) REFERENCES analysis_plans (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE analysis_plan_changes ADD CONSTRAINT fk_analysis_plan_changes_to_plan_id
  FOREIGN KEY (project_id, to_plan_id) REFERENCES analysis_plans (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE analysis_plan_changes ADD CONSTRAINT fk_analysis_plan_changes_proposal_id
  FOREIGN KEY (project_id, proposal_id) REFERENCES solution_proposals (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;

-- Refuses changes to the parts of a final row.
-- Arguments: parent table, link column, status column, final values.
CREATE FUNCTION brains_freeze_child() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
  parent uuid;
  state text;
BEGIN
  IF session_user <> 'brains_privacy' THEN
    FOREACH parent IN ARRAY ARRAY[
      CASE WHEN TG_OP <> 'INSERT' THEN (to_jsonb(OLD) ->> TG_ARGV[1])::uuid END,
      CASE WHEN TG_OP <> 'DELETE' THEN (to_jsonb(NEW) ->> TG_ARGV[1])::uuid END]
    LOOP
      CONTINUE WHEN parent IS NULL;
      EXECUTE format('SELECT %I FROM %I WHERE id = $1 FOR SHARE', TG_ARGV[2], TG_ARGV[0])
        INTO state USING parent;
      IF state = ANY (string_to_array(TG_ARGV[3], ',')) THEN
        RAISE EXCEPTION '% belongs to a final % and cannot change', TG_TABLE_NAME, TG_ARGV[0]
          USING ERRCODE = 'BR001';
      END IF;
    END LOOP;
  END IF;
  RETURN CASE TG_OP WHEN 'DELETE' THEN OLD ELSE NEW END;
END $$;

-- A locked plan and its parts are final. Only when a newer one took over may still be written.
CREATE TRIGGER t0_freeze BEFORE UPDATE OR DELETE ON analysis_plans FOR EACH ROW
  EXECUTE FUNCTION brains_freeze('status', 'locked', 'superseded_at');
CREATE TRIGGER t0_freeze_child BEFORE INSERT OR UPDATE OR DELETE ON analysis_plan_steps
  FOR EACH ROW
  EXECUTE FUNCTION brains_freeze_child('analysis_plans', 'plan_id', 'status', 'locked');
CREATE TRIGGER t0_freeze_child BEFORE INSERT OR UPDATE OR DELETE ON plan_step_variables
  FOR EACH ROW
  EXECUTE FUNCTION brains_freeze_child('analysis_plans', 'plan_id', 'status', 'locked');
""")
    for table in TABLES:
        op.execute(f"""
GRANT SELECT, INSERT ON {table} TO brains_app;
GRANT SELECT, DELETE ON {table} TO brains_privacy;
GRANT SELECT ON {table} TO brains_viewer;
ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
CREATE POLICY app_access ON {table} TO brains_app
  USING (project_id = (SELECT brains_project()))
  WITH CHECK (project_id = (SELECT brains_project()));
CREATE POLICY privacy_access ON {table} TO brains_privacy USING (true) WITH CHECK (true);
CREATE POLICY viewer_access ON {table} FOR SELECT TO brains_viewer
  USING (project_id = (SELECT brains_project()));
""")
    for table in CHANGING:
        op.execute(f"""
GRANT UPDATE ON {table} TO brains_app;
CREATE TRIGGER t1_touch BEFORE UPDATE ON {table} FOR EACH ROW EXECUTE FUNCTION brains_touch();
""")
    for table in ONLY_ADDED:
        op.execute(f"CREATE TRIGGER t0_freeze BEFORE UPDATE OR DELETE ON {table} {FROZEN}")
    op.execute(
        "GRANT DELETE ON reference_objectives, analysis_plan_steps, plan_step_variables "
        "TO brains_app"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE solution_proposals DROP COLUMN asked")
    op.execute(f"DROP TABLE {', '.join(reversed(TABLES))} CASCADE")
    op.execute("DROP FUNCTION brains_freeze_child()")
