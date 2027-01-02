"""Forms: questionnaires, checklists, extraction forms and guides"""

from alembic import op

revision = "0020"
down_revision = "0019"

PARTS = ("instrument_sections", "instrument_questions", "choice_options", "question_components")
TABLES = ("research_instruments", "instrument_versions", *PARTS)


def upgrade() -> None:
    op.execute("""
-- A questionnaire, checklist, extraction form or interview guide.
CREATE TABLE research_instruments (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_research_instruments_project_id REFERENCES projects ON DELETE CASCADE,
  kind text NOT NULL
    CONSTRAINT ck_research_instruments_kind
    CHECK (kind IN (
      'questionnaire', 'observation_checklist', 'record_extraction', 'interview_guide',
      'focus_group_guide')),
  title text NOT NULL,
  archived_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_research_instruments_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_research_instruments_project_id_id
  ON research_instruments (project_id, id);

-- One version of a form. Locked once published.
CREATE TABLE instrument_versions (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_instrument_versions_project_id REFERENCES projects ON DELETE CASCADE,
  instrument_id uuid NOT NULL,
  number integer NOT NULL CONSTRAINT ck_instrument_versions_number CHECK (number > 0),
  status text NOT NULL DEFAULT 'draft'
    CONSTRAINT ck_instrument_versions_status
    CHECK (status IN ('draft', 'published')),
  languages text[] NOT NULL DEFAULT '{en}'
    CONSTRAINT ck_instrument_versions_languages CHECK (cardinality(languages) > 0),
  requires_consent boolean NOT NULL DEFAULT false,
  consent_text jsonb,
  gps_enabled boolean NOT NULL DEFAULT false,
  definition_sha256 bytea,
  published_at timestamptz,
  published_by uuid CONSTRAINT fk_instrument_versions_published_by REFERENCES users,
  retired_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_instrument_versions_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  CONSTRAINT ck_instrument_versions_rule_1
    CHECK ((status = 'published')
      = (published_at is not null and published_by is not null
        and definition_sha256 is not null)),
  CONSTRAINT ck_instrument_versions_rule_2
    CHECK (not requires_consent or status = 'draft' or consent_text is not null)
);
CREATE UNIQUE INDEX uq_instrument_versions_project_id_id ON instrument_versions (project_id, id);
CREATE UNIQUE INDEX uq_instrument_versions_1 ON instrument_versions (instrument_id, number);
CREATE UNIQUE INDEX uq_instrument_versions_p1
  ON instrument_versions (instrument_id) WHERE status = 'draft';

-- A group of questions.
CREATE TABLE instrument_sections (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_instrument_sections_project_id REFERENCES projects ON DELETE CASCADE,
  version_id uuid NOT NULL,
  title jsonb NOT NULL,
  position integer NOT NULL,
  relevance jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_instrument_sections_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_instrument_sections_project_id_id ON instrument_sections (project_id, id);
CREATE UNIQUE INDEX uq_instrument_sections_1 ON instrument_sections (version_id, position);
CREATE UNIQUE INDEX uq_instrument_sections_2
  ON instrument_sections (project_id, version_id, id);

-- One question or field.
CREATE TABLE instrument_questions (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_instrument_questions_project_id REFERENCES projects ON DELETE CASCADE,
  version_id uuid NOT NULL,
  section_id uuid NOT NULL,
  repeat_group_id uuid,
  question_key text NOT NULL
    CONSTRAINT ck_instrument_questions_question_key
    CHECK (question_key ~ '^[a-z][a-z0-9_]{0,31}$'),
  question_type text NOT NULL
    CONSTRAINT ck_instrument_questions_question_type
    CHECK (question_type IN (
      'short_text', 'long_text', 'integer', 'decimal', 'date', 'time', 'single_select',
      'multiple_select', 'yes_no', 'rating', 'location', 'image', 'audio', 'file', 'consent',
      'calculated', 'repeat_group')),
  label jsonb NOT NULL,
  hint jsonb,
  position integer NOT NULL,
  is_required boolean NOT NULL DEFAULT false,
  constraints jsonb NOT NULL DEFAULT '{}',
  relevance jsonb,
  calculation jsonb,
  is_identifier boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_instrument_questions_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  CONSTRAINT ck_instrument_questions_rule_1
    CHECK (question_type <> 'calculated' or calculation is not null)
);
CREATE UNIQUE INDEX uq_instrument_questions_project_id_id
  ON instrument_questions (project_id, id);
CREATE UNIQUE INDEX uq_instrument_questions_1
  ON instrument_questions (version_id, question_key);
CREATE UNIQUE INDEX uq_instrument_questions_2
  ON instrument_questions (project_id, version_id, id);
CREATE INDEX ix_instrument_questions_repeat_group_id ON instrument_questions (repeat_group_id);
CREATE INDEX ix_instrument_questions_q1 ON instrument_questions (section_id, position);

-- An answer choice.
CREATE TABLE choice_options (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_choice_options_project_id REFERENCES projects ON DELETE CASCADE,
  version_id uuid NOT NULL,
  question_id uuid NOT NULL,
  value text NOT NULL,
  label jsonb NOT NULL,
  position integer NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_choice_options_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_choice_options_project_id_id ON choice_options (project_id, id);
CREATE UNIQUE INDEX uq_choice_options_1 ON choice_options (question_id, value);
CREATE INDEX ix_choice_options_version_id ON choice_options (version_id);

-- Links a question to its objective, research question, hypothesis or variable.
CREATE TABLE question_components (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_question_components_project_id REFERENCES projects ON DELETE CASCADE,
  version_id uuid NOT NULL,
  question_id uuid NOT NULL,
  component_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_question_components_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_question_components_project_id_id ON question_components (project_id, id);
CREATE UNIQUE INDEX uq_question_components_1 ON question_components (question_id, component_id);
CREATE INDEX ix_question_components_version_id ON question_components (version_id);
CREATE INDEX ix_question_components_component_id ON question_components (component_id);

ALTER TABLE instrument_versions ADD CONSTRAINT fk_instrument_versions_instrument_id
  FOREIGN KEY (project_id, instrument_id) REFERENCES research_instruments (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE instrument_sections ADD CONSTRAINT fk_instrument_sections_version_id
  FOREIGN KEY (project_id, version_id) REFERENCES instrument_versions (project_id, id)
  ON DELETE CASCADE;
-- These links also hold the version, so that no part of a published form can pass as a draft's.
ALTER TABLE instrument_questions ADD CONSTRAINT fk_instrument_questions_section_id
  FOREIGN KEY (project_id, version_id, section_id)
  REFERENCES instrument_sections (project_id, version_id, id) ON DELETE CASCADE;
ALTER TABLE instrument_questions ADD CONSTRAINT fk_instrument_questions_repeat_group_id
  FOREIGN KEY (project_id, version_id, repeat_group_id)
  REFERENCES instrument_questions (project_id, version_id, id) ON DELETE CASCADE;
ALTER TABLE choice_options ADD CONSTRAINT fk_choice_options_question_id
  FOREIGN KEY (project_id, version_id, question_id)
  REFERENCES instrument_questions (project_id, version_id, id) ON DELETE CASCADE;
ALTER TABLE question_components ADD CONSTRAINT fk_question_components_question_id
  FOREIGN KEY (project_id, version_id, question_id)
  REFERENCES instrument_questions (project_id, version_id, id) ON DELETE CASCADE;
ALTER TABLE question_components ADD CONSTRAINT fk_question_components_component_id
  FOREIGN KEY (project_id, component_id) REFERENCES research_components (project_id, id)
  ON DELETE CASCADE;

CREATE TRIGGER t0_freeze BEFORE UPDATE OR DELETE ON instrument_versions FOR EACH ROW
  EXECUTE FUNCTION brains_freeze('status', 'published', 'retired_at');
""")
    for table in PARTS:
        op.execute(f"""
CREATE TRIGGER t0_freeze_child BEFORE INSERT OR UPDATE OR DELETE ON {table} FOR EACH ROW
  EXECUTE FUNCTION brains_freeze_child('instrument_versions', 'version_id', 'status', 'published');
GRANT DELETE ON {table} TO brains_app;
""")
    for table in TABLES:
        op.execute(f"""
CREATE TRIGGER t1_touch BEFORE UPDATE ON {table} FOR EACH ROW EXECUTE FUNCTION brains_touch();
GRANT SELECT, INSERT, UPDATE ON {table} TO brains_app;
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


def downgrade() -> None:
    op.execute(f"DROP TABLE {', '.join(reversed(TABLES))}")
