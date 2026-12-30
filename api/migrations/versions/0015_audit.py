"""Research parts and their links, audits, solutions, practice scores and supervisor comments"""

from alembic import op

revision = "0015"
down_revision = "0014"

CHANGING = (
    "stale_marks",
    "research_components",
    "research_objectives",
    "research_questions",
    "hypotheses",
    "research_variables",
    "research_methods",
    "research_links",
    "section_components",
    "solution_proposals",
    "proposal_changes",
    "research_audits",
    "research_issues",
    "feedback_items",
)
ONLY_ADDED = (
    "research_component_versions",
    "issue_components",
    "mock_exam_scores",
    "mock_exam_parts",
    "mock_exam_losses",
)
TABLES = (*CHANGING, *ONLY_ADDED)
FROZEN = "FOR EACH ROW EXECUTE FUNCTION brains_freeze('*', '', '')"


def upgrade() -> None:
    op.execute("""
-- "Out of date" flags on work whose source has changed.
CREATE TABLE stale_marks (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_stale_marks_project_id REFERENCES projects ON DELETE CASCADE,
  target_kind text NOT NULL
    CONSTRAINT ck_stale_marks_target_kind
    CHECK (target_kind IN (
      'section', 'component', 'dataset_version', 'analysis_run', 'analysis_plan',
      'instrument_version', 'claim_check', 'similarity_report', 'export_package')),
  target_id uuid NOT NULL,
  cause_kind text NOT NULL,
  cause_id uuid NOT NULL,
  cleared_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_stale_marks_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_stale_marks_project_id_id ON stale_marks (project_id, id);
CREATE UNIQUE INDEX uq_stale_marks_p1
  ON stale_marks (project_id, target_kind, target_id, cause_kind, cause_id)
  WHERE cleared_at IS NULL;

-- Any part of the research: title, problem, objective, variable and so on.
-- The typed tables below add detail.
CREATE TABLE research_components (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_research_components_project_id REFERENCES projects ON DELETE CASCADE,
  kind text NOT NULL
    CONSTRAINT ck_research_components_kind
    CHECK (kind IN (
      'title', 'abstract', 'background', 'problem_statement', 'objective', 'question',
      'hypothesis', 'significance', 'scope', 'limitation', 'theoretical_framework',
      'conceptual_framework', 'literature_theme', 'research_gap', 'design',
      'study_area', 'population', 'sampling', 'sample_size', 'data_source',
      'collection_method', 'instrument_note', 'variable', 'analysis_note', 'ethics',
      'finding', 'discussion', 'conclusion', 'recommendation')),
  label text,
  content text NOT NULL,
  position integer NOT NULL DEFAULT 0,
  version integer NOT NULL DEFAULT 1,
  status text NOT NULL DEFAULT 'suggested'
    CONSTRAINT ck_research_components_status
    CHECK (status IN ('suggested', 'confirmed', 'removed')),
  source_section_id uuid,
  source_page integer,
  source_excerpt text,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_research_components_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_research_components_project_id_id
  ON research_components (project_id, id);
CREATE UNIQUE INDEX uq_research_components_1 ON research_components (project_id, id, kind);
CREATE INDEX ix_research_components_source_section_id
  ON research_components (source_section_id);
CREATE INDEX ix_research_components_q1 ON research_components (project_id, kind, position);
CREATE UNIQUE INDEX uq_research_components_p1
  ON research_components (project_id) WHERE kind = 'title' AND status = 'confirmed';

-- Earlier wording of a component.
CREATE TABLE research_component_versions (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_research_component_versions_project_id REFERENCES projects ON DELETE CASCADE,
  component_id uuid NOT NULL,
  version integer NOT NULL,
  content text NOT NULL,
  details jsonb NOT NULL DEFAULT '{}',
  proposal_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_research_component_versions_created_by REFERENCES users
);
CREATE UNIQUE INDEX uq_research_component_versions_project_id_id
  ON research_component_versions (project_id, id);
CREATE UNIQUE INDEX uq_research_component_versions_1
  ON research_component_versions (component_id, version);
CREATE INDEX ix_research_component_versions_proposal_id
  ON research_component_versions (proposal_id);

-- Extra fields for an objective.
CREATE TABLE research_objectives (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_research_objectives_project_id REFERENCES projects ON DELETE CASCADE,
  kind text NOT NULL DEFAULT 'objective'
    CONSTRAINT ck_research_objectives_kind
    CHECK (kind IN ('objective')),
  scope text NOT NULL
    CONSTRAINT ck_research_objectives_scope
    CHECK (scope IN ('general', 'specific')),
  general_objective_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_research_objectives_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  CONSTRAINT ck_research_objectives_rule_1
    CHECK (scope = 'specific' or general_objective_id is null)
);
CREATE UNIQUE INDEX uq_research_objectives_project_id_id
  ON research_objectives (project_id, id);
CREATE INDEX ix_research_objectives_general_objective_id
  ON research_objectives (general_objective_id);

-- Extra fields for a research question.
CREATE TABLE research_questions (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_research_questions_project_id REFERENCES projects ON DELETE CASCADE,
  kind text NOT NULL DEFAULT 'question'
    CONSTRAINT ck_research_questions_kind
    CHECK (kind IN ('question')),
  objective_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_research_questions_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_research_questions_project_id_id ON research_questions (project_id, id);
CREATE INDEX ix_research_questions_objective_id ON research_questions (objective_id);

-- Extra fields for a hypothesis.
CREATE TABLE hypotheses (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_hypotheses_project_id REFERENCES projects ON DELETE CASCADE,
  kind text NOT NULL DEFAULT 'hypothesis'
    CONSTRAINT ck_hypotheses_kind
    CHECK (kind IN ('hypothesis')),
  objective_id uuid,
  question_id uuid,
  null_statement text,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_hypotheses_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_hypotheses_project_id_id ON hypotheses (project_id, id);
CREATE INDEX ix_hypotheses_objective_id ON hypotheses (objective_id);
CREATE INDEX ix_hypotheses_question_id ON hypotheses (question_id);

-- Extra fields for a variable.
CREATE TABLE research_variables (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_research_variables_project_id REFERENCES projects ON DELETE CASCADE,
  kind text NOT NULL DEFAULT 'variable'
    CONSTRAINT ck_research_variables_kind
    CHECK (kind IN ('variable')),
  name text NOT NULL,
  role text NOT NULL
    CONSTRAINT ck_research_variables_role
    CHECK (role IN (
      'dependent', 'independent', 'confounder', 'mediator', 'moderator', 'descriptive')),
  measurement text
    CONSTRAINT ck_research_variables_measurement
    CHECK (measurement IN ('nominal', 'ordinal', 'interval', 'ratio')),
  operational_definition text,
  unit text,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_research_variables_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_research_variables_project_id_id ON research_variables (project_id, id);
CREATE UNIQUE INDEX uq_research_variables_1 ON research_variables (project_id, name);

-- Extra fields for design, sampling and collection methods.
CREATE TABLE research_methods (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_research_methods_project_id REFERENCES projects ON DELETE CASCADE,
  kind text NOT NULL
    CONSTRAINT ck_research_methods_kind
    CHECK (kind IN ('design', 'sampling', 'collection_method', 'population', 'study_area')),
  method_key text,
  details jsonb NOT NULL DEFAULT '{}',
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_research_methods_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_research_methods_project_id_id ON research_methods (project_id, id);

-- A link between two components, such as a question that answers an objective.
CREATE TABLE research_links (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_research_links_project_id REFERENCES projects ON DELETE CASCADE,
  from_component_id uuid NOT NULL,
  to_component_id uuid NOT NULL,
  relation text NOT NULL
    CONSTRAINT ck_research_links_relation
    CHECK (relation IN (
      'supports', 'answers', 'tests', 'measures', 'uses', 'addresses', 'contradicts',
      'concludes')),
  status text NOT NULL DEFAULT 'suggested'
    CONSTRAINT ck_research_links_status
    CHECK (status IN ('suggested', 'confirmed')),
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_research_links_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  CONSTRAINT ck_research_links_rule_1 CHECK (from_component_id <> to_component_id)
);
CREATE UNIQUE INDEX uq_research_links_project_id_id ON research_links (project_id, id);
CREATE UNIQUE INDEX uq_research_links_1
  ON research_links (from_component_id, to_component_id, relation);
CREATE INDEX ix_research_links_to_component_id ON research_links (to_component_id);

-- Which sections talk about which components.
CREATE TABLE section_components (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_section_components_project_id REFERENCES projects ON DELETE CASCADE,
  section_id uuid NOT NULL,
  component_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_section_components_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_section_components_project_id_id ON section_components (project_id, id);
CREATE UNIQUE INDEX uq_section_components_1 ON section_components (section_id, component_id);
CREATE INDEX ix_section_components_component_id ON section_components (component_id);

-- One prepared change, waiting for a decision. Used by every module.
CREATE TABLE solution_proposals (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_solution_proposals_project_id REFERENCES projects ON DELETE CASCADE,
  kind text NOT NULL
    CONSTRAINT ck_solution_proposals_kind
    CHECK (kind IN (
      'text_fix', 'structure_change', 'cleaning', 'plan_change', 'objective_rewrite',
      'draft', 'feedback_reply', 'undo')),
  origin text NOT NULL
    CONSTRAINT ck_solution_proposals_origin
    CHECK (origin IN ('ai', 'rule', 'researcher')),
  status text NOT NULL DEFAULT 'preparing'
    CONSTRAINT ck_solution_proposals_status
    CHECK (status IN ('preparing', 'ready', 'applied', 'rejected', 'failed', 'out_of_date')),
  job_id uuid
    CONSTRAINT fk_solution_proposals_job_id REFERENCES jobs ON DELETE SET NULL,
  issue_id uuid,
  feedback_item_id uuid,
  problem text NOT NULL,
  solution text,
  rationale text,
  remaining_weakness text,
  alternatives jsonb NOT NULL DEFAULT '[]',
  decided_by uuid CONSTRAINT fk_solution_proposals_decided_by REFERENCES users,
  decided_at timestamptz,
  reject_reason text,
  undoes_proposal_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_solution_proposals_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  CONSTRAINT ck_solution_proposals_rule_1
    CHECK (status not in ('applied','rejected')
      OR (decided_by is not null and decided_at is not null)),
  CONSTRAINT ck_solution_proposals_rule_2
    CHECK ((kind = 'undo') = (undoes_proposal_id is not null))
);
CREATE UNIQUE INDEX uq_solution_proposals_project_id_id ON solution_proposals (project_id, id);
CREATE INDEX ix_solution_proposals_job_id ON solution_proposals (job_id);
CREATE INDEX ix_solution_proposals_issue_id ON solution_proposals (issue_id);
CREATE INDEX ix_solution_proposals_feedback_item_id ON solution_proposals (feedback_item_id);
CREATE INDEX ix_solution_proposals_undoes_proposal_id
  ON solution_proposals (undoes_proposal_id);
CREATE INDEX ix_solution_proposals_q1
  ON solution_proposals (project_id, status, created_at desc);
CREATE UNIQUE INDEX uq_solution_proposals_p1
  ON solution_proposals (undoes_proposal_id) WHERE status = 'applied';

-- The typed changes inside a proposal, with before and after.
CREATE TABLE proposal_changes (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_proposal_changes_project_id REFERENCES projects ON DELETE CASCADE,
  proposal_id uuid NOT NULL,
  position integer NOT NULL,
  operation text NOT NULL,
  target_kind text NOT NULL
    CONSTRAINT ck_proposal_changes_target_kind
    CHECK (target_kind IN (
      'section', 'component', 'instrument', 'dataset', 'plan', 'feedback_item',
      'rule_override', 'project')),
  target_id uuid NOT NULL,
  base_version integer NOT NULL,
  before jsonb,
  after jsonb NOT NULL,
  edited_after jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_proposal_changes_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_proposal_changes_project_id_id ON proposal_changes (project_id, id);
CREATE UNIQUE INDEX uq_proposal_changes_1 ON proposal_changes (proposal_id, position);
CREATE UNIQUE INDEX uq_proposal_changes_2
  ON proposal_changes (proposal_id, target_kind, target_id, operation);

-- One audit of a document snapshot.
CREATE TABLE research_audits (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_research_audits_project_id REFERENCES projects ON DELETE CASCADE,
  document_version_id uuid NOT NULL,
  job_id uuid
    CONSTRAINT fk_research_audits_job_id REFERENCES jobs ON DELETE SET NULL,
  status text NOT NULL DEFAULT 'queued'
    CONSTRAINT ck_research_audits_status
    CHECK (status IN ('queued', 'running', 'succeeded', 'failed')),
  prompt_version text,
  summary jsonb NOT NULL DEFAULT '{}',
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_research_audits_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_research_audits_project_id_id ON research_audits (project_id, id);
CREATE INDEX ix_research_audits_document_version_id ON research_audits (document_version_id);
CREATE INDEX ix_research_audits_job_id ON research_audits (job_id);

-- One problem found, with its place in the text.
CREATE TABLE research_issues (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_research_issues_project_id REFERENCES projects ON DELETE CASCADE,
  audit_id uuid,
  number integer NOT NULL,
  category text NOT NULL
    CONSTRAINT ck_research_issues_category
    CHECK (category IN (
      'title', 'background', 'problem', 'objectives', 'literature', 'methodology',
      'consistency', 'format', 'references', 'analysis', 'results', 'discussion')),
  severity text NOT NULL
    CONSTRAINT ck_research_issues_severity
    CHECK (severity IN ('critical', 'major', 'moderate', 'minor')),
  certainty text NOT NULL
    CONSTRAINT ck_research_issues_certainty
    CHECK (certainty IN ('definite', 'recommendation', 'judgement')),
  title text NOT NULL,
  explanation text NOT NULL,
  why_it_matters text NOT NULL,
  recommendation text NOT NULL,
  suggested_text text,
  section_id uuid,
  section_version_id uuid,
  page integer,
  paragraph integer,
  status text NOT NULL DEFAULT 'open'
    CONSTRAINT ck_research_issues_status
    CHECK (status IN ('open', 'resolved')),
  recheck jsonb,
  resolved_by uuid CONSTRAINT fk_research_issues_resolved_by REFERENCES users,
  resolved_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_research_issues_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  CONSTRAINT ck_research_issues_rule_1
    CHECK ((status = 'resolved') = (resolved_at is not null and resolved_by is not null))
);
CREATE UNIQUE INDEX uq_research_issues_project_id_id ON research_issues (project_id, id);
CREATE UNIQUE INDEX uq_research_issues_1 ON research_issues (project_id, number);
CREATE INDEX ix_research_issues_audit_id ON research_issues (audit_id);
CREATE INDEX ix_research_issues_section_id ON research_issues (section_id);
CREATE INDEX ix_research_issues_section_version_id ON research_issues (section_version_id);
CREATE INDEX ix_research_issues_q1 ON research_issues (project_id, status, severity);

-- Components affected by an issue.
CREATE TABLE issue_components (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_issue_components_project_id REFERENCES projects ON DELETE CASCADE,
  issue_id uuid NOT NULL,
  component_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_issue_components_created_by REFERENCES users
);
CREATE UNIQUE INDEX uq_issue_components_project_id_id ON issue_components (project_id, id);
CREATE UNIQUE INDEX uq_issue_components_1 ON issue_components (issue_id, component_id);
CREATE INDEX ix_issue_components_component_id ON issue_components (component_id);

-- One practice score. Never a university mark.
CREATE TABLE mock_exam_scores (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_mock_exam_scores_project_id REFERENCES projects ON DELETE CASCADE,
  document_version_id uuid NOT NULL,
  rule_pack_id uuid NOT NULL
    CONSTRAINT fk_mock_exam_scores_rule_pack_id REFERENCES rule_packs,
  marks_available numeric(6,2) NOT NULL
    CONSTRAINT ck_mock_exam_scores_marks_available
    CHECK (marks_available > 0),
  marks_awarded numeric(6,2) NOT NULL,
  scaled_score numeric(5,2) NOT NULL
    CONSTRAINT ck_mock_exam_scores_scaled_score
    CHECK (scaled_score between 0 and 100),
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_mock_exam_scores_created_by REFERENCES users,
  CONSTRAINT ck_mock_exam_scores_rule_1 CHECK (marks_awarded between 0 and marks_available)
);
CREATE UNIQUE INDEX uq_mock_exam_scores_project_id_id ON mock_exam_scores (project_id, id);
CREATE INDEX ix_mock_exam_scores_document_version_id ON mock_exam_scores (document_version_id);
CREATE INDEX ix_mock_exam_scores_rule_pack_id ON mock_exam_scores (rule_pack_id);

-- Marks for one part of the mark sheet.
CREATE TABLE mock_exam_parts (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_mock_exam_parts_project_id REFERENCES projects ON DELETE CASCADE,
  score_id uuid NOT NULL,
  part_key text NOT NULL,
  marks_available numeric(5,2) NOT NULL,
  marks_awarded numeric(5,2) NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_mock_exam_parts_created_by REFERENCES users,
  CONSTRAINT ck_mock_exam_parts_rule_1 CHECK (marks_awarded between 0 and marks_available)
);
CREATE UNIQUE INDEX uq_mock_exam_parts_project_id_id ON mock_exam_parts (project_id, id);
CREATE UNIQUE INDEX uq_mock_exam_parts_1 ON mock_exam_parts (score_id, part_key);

-- Why marks were lost, where, and the issue to fix.
CREATE TABLE mock_exam_losses (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_mock_exam_losses_project_id REFERENCES projects ON DELETE CASCADE,
  part_id uuid NOT NULL,
  marks_lost numeric(5,2) NOT NULL
    CONSTRAINT ck_mock_exam_losses_marks_lost
    CHECK (marks_lost > 0),
  reason text NOT NULL,
  page integer,
  location text NOT NULL,
  issue_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_mock_exam_losses_created_by REFERENCES users
);
CREATE UNIQUE INDEX uq_mock_exam_losses_project_id_id ON mock_exam_losses (project_id, id);
CREATE INDEX ix_mock_exam_losses_part_id ON mock_exam_losses (part_id);
CREATE INDEX ix_mock_exam_losses_issue_id ON mock_exam_losses (issue_id);

-- A supervisor's comment, typed in by the researcher.
CREATE TABLE feedback_items (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_feedback_items_project_id REFERENCES projects ON DELETE CASCADE,
  number integer NOT NULL,
  comment text NOT NULL,
  section_id uuid,
  received_on date,
  reply text,
  before_version_id uuid,
  after_version_id uuid,
  similar_to_id uuid,
  status text NOT NULL DEFAULT 'open'
    CONSTRAINT ck_feedback_items_status
    CHECK (status IN ('open', 'resolved')),
  resolved_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_feedback_items_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  CONSTRAINT ck_feedback_items_rule_1 CHECK ((status = 'resolved') = (resolved_at is not null)),
  CONSTRAINT ck_feedback_items_rule_2 CHECK (status = 'open' or reply is not null)
);
CREATE UNIQUE INDEX uq_feedback_items_project_id_id ON feedback_items (project_id, id);
CREATE UNIQUE INDEX uq_feedback_items_1 ON feedback_items (project_id, number);
CREATE INDEX ix_feedback_items_section_id ON feedback_items (section_id);
CREATE INDEX ix_feedback_items_before_version_id ON feedback_items (before_version_id);
CREATE INDEX ix_feedback_items_after_version_id ON feedback_items (after_version_id);
CREATE INDEX ix_feedback_items_similar_to_id ON feedback_items (similar_to_id);

ALTER TABLE research_components ADD CONSTRAINT fk_research_components_source_section_id
  FOREIGN KEY (project_id, source_section_id) REFERENCES document_sections (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE research_component_versions
  ADD CONSTRAINT fk_research_component_versions_component_id
  FOREIGN KEY (project_id, component_id) REFERENCES research_components (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE research_component_versions
  ADD CONSTRAINT fk_research_component_versions_proposal_id
  FOREIGN KEY (project_id, proposal_id) REFERENCES solution_proposals (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE research_objectives ADD CONSTRAINT fk_research_objectives_component
  FOREIGN KEY (project_id, id, kind) REFERENCES research_components (project_id, id, kind)
  ON DELETE CASCADE;
ALTER TABLE research_objectives ADD CONSTRAINT fk_research_objectives_general_objective_id
  FOREIGN KEY (project_id, general_objective_id) REFERENCES research_objectives (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE research_questions ADD CONSTRAINT fk_research_questions_component
  FOREIGN KEY (project_id, id, kind) REFERENCES research_components (project_id, id, kind)
  ON DELETE CASCADE;
ALTER TABLE research_questions ADD CONSTRAINT fk_research_questions_objective_id
  FOREIGN KEY (project_id, objective_id) REFERENCES research_objectives (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE hypotheses ADD CONSTRAINT fk_hypotheses_component
  FOREIGN KEY (project_id, id, kind) REFERENCES research_components (project_id, id, kind)
  ON DELETE CASCADE;
ALTER TABLE hypotheses ADD CONSTRAINT fk_hypotheses_objective_id
  FOREIGN KEY (project_id, objective_id) REFERENCES research_objectives (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE hypotheses ADD CONSTRAINT fk_hypotheses_question_id
  FOREIGN KEY (project_id, question_id) REFERENCES research_questions (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE research_variables ADD CONSTRAINT fk_research_variables_component
  FOREIGN KEY (project_id, id, kind) REFERENCES research_components (project_id, id, kind)
  ON DELETE CASCADE;
ALTER TABLE research_methods ADD CONSTRAINT fk_research_methods_component
  FOREIGN KEY (project_id, id, kind) REFERENCES research_components (project_id, id, kind)
  ON DELETE CASCADE;
ALTER TABLE research_links ADD CONSTRAINT fk_research_links_from_component_id
  FOREIGN KEY (project_id, from_component_id) REFERENCES research_components (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE research_links ADD CONSTRAINT fk_research_links_to_component_id
  FOREIGN KEY (project_id, to_component_id) REFERENCES research_components (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE section_components ADD CONSTRAINT fk_section_components_section_id
  FOREIGN KEY (project_id, section_id) REFERENCES document_sections (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE section_components ADD CONSTRAINT fk_section_components_component_id
  FOREIGN KEY (project_id, component_id) REFERENCES research_components (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE solution_proposals ADD CONSTRAINT fk_solution_proposals_issue_id
  FOREIGN KEY (project_id, issue_id) REFERENCES research_issues (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE solution_proposals ADD CONSTRAINT fk_solution_proposals_feedback_item_id
  FOREIGN KEY (project_id, feedback_item_id) REFERENCES feedback_items (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE solution_proposals ADD CONSTRAINT fk_solution_proposals_undoes_proposal_id
  FOREIGN KEY (project_id, undoes_proposal_id) REFERENCES solution_proposals (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE proposal_changes ADD CONSTRAINT fk_proposal_changes_proposal_id
  FOREIGN KEY (project_id, proposal_id) REFERENCES solution_proposals (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE research_audits ADD CONSTRAINT fk_research_audits_document_version_id
  FOREIGN KEY (project_id, document_version_id) REFERENCES document_versions (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE research_issues ADD CONSTRAINT fk_research_issues_audit_id
  FOREIGN KEY (project_id, audit_id) REFERENCES research_audits (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE research_issues ADD CONSTRAINT fk_research_issues_section_id
  FOREIGN KEY (project_id, section_id) REFERENCES document_sections (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE research_issues ADD CONSTRAINT fk_research_issues_section_version_id
  FOREIGN KEY (project_id, section_version_id) REFERENCES section_versions (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE issue_components ADD CONSTRAINT fk_issue_components_issue_id
  FOREIGN KEY (project_id, issue_id) REFERENCES research_issues (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE issue_components ADD CONSTRAINT fk_issue_components_component_id
  FOREIGN KEY (project_id, component_id) REFERENCES research_components (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE mock_exam_scores ADD CONSTRAINT fk_mock_exam_scores_document_version_id
  FOREIGN KEY (project_id, document_version_id) REFERENCES document_versions (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE mock_exam_parts ADD CONSTRAINT fk_mock_exam_parts_score_id
  FOREIGN KEY (project_id, score_id) REFERENCES mock_exam_scores (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE mock_exam_losses ADD CONSTRAINT fk_mock_exam_losses_part_id
  FOREIGN KEY (project_id, part_id) REFERENCES mock_exam_parts (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE mock_exam_losses ADD CONSTRAINT fk_mock_exam_losses_issue_id
  FOREIGN KEY (project_id, issue_id) REFERENCES research_issues (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE feedback_items ADD CONSTRAINT fk_feedback_items_section_id
  FOREIGN KEY (project_id, section_id) REFERENCES document_sections (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE feedback_items ADD CONSTRAINT fk_feedback_items_before_version_id
  FOREIGN KEY (project_id, before_version_id) REFERENCES section_versions (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE feedback_items ADD CONSTRAINT fk_feedback_items_after_version_id
  FOREIGN KEY (project_id, after_version_id) REFERENCES section_versions (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE feedback_items ADD CONSTRAINT fk_feedback_items_similar_to_id
  FOREIGN KEY (project_id, similar_to_id) REFERENCES feedback_items (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;

-- Which solution a saved text came from.
ALTER TABLE section_versions ADD COLUMN proposal_id uuid,
  ADD CONSTRAINT fk_section_versions_proposal_id FOREIGN KEY (project_id, proposal_id)
  REFERENCES solution_proposals (project_id, id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE document_versions ADD COLUMN proposal_id uuid,
  ADD CONSTRAINT fk_document_versions_proposal_id FOREIGN KEY (project_id, proposal_id)
  REFERENCES solution_proposals (project_id, id) DEFERRABLE INITIALLY DEFERRED;
CREATE INDEX ix_section_versions_proposal_id ON section_versions (proposal_id);
CREATE INDEX ix_document_versions_proposal_id ON document_versions (proposal_id);

-- A decision is final, and so is what was decided about. Old jobs may still be cleared away.
CREATE TRIGGER t0_freeze BEFORE UPDATE OR DELETE ON solution_proposals FOR EACH ROW
  EXECUTE FUNCTION brains_freeze('status', 'applied,rejected', 'job_id');
CREATE FUNCTION brains_freeze_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF session_user <> 'brains_privacy' AND EXISTS (SELECT 1 FROM solution_proposals p
     WHERE p.id = coalesce(OLD.proposal_id, NEW.proposal_id)
     AND p.status IN ('applied', 'rejected')) THEN
    RAISE EXCEPTION 'The solution of change % is decided', coalesce(OLD.id, NEW.id)
      USING ERRCODE = 'BR001';
  END IF;
  RETURN CASE TG_OP WHEN 'DELETE' THEN OLD ELSE NEW END;
END $$;
CREATE TRIGGER t0_freeze BEFORE INSERT OR UPDATE OR DELETE ON proposal_changes
  FOR EACH ROW EXECUTE FUNCTION brains_freeze_change();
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
    op.execute("GRANT DELETE ON research_links, section_components, proposal_changes TO brains_app")


def downgrade() -> None:
    op.execute("""
ALTER TABLE section_versions DROP COLUMN proposal_id;
ALTER TABLE document_versions DROP COLUMN proposal_id;
""")
    op.execute(f"DROP TABLE {', '.join(reversed(TABLES))} CASCADE")
    op.execute("DROP FUNCTION brains_freeze_change()")
