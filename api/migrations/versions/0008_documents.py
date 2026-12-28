"""Documents, their sections, and saved versions that never change"""

from alembic import op

revision = "0008"
down_revision = "0007"

TABLES = (
    "documents",
    "document_sections",
    "section_versions",
    "document_versions",
    "document_version_sections",
)
SAVED = TABLES[2:]


def upgrade() -> None:
    op.execute("""
-- An uploaded document, or one being written in BRAINS.
CREATE TABLE documents (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_documents_project_id REFERENCES projects ON DELETE CASCADE,
  kind text NOT NULL CONSTRAINT ck_documents_kind
    CHECK (kind IN ('proposal', 'dissertation', 'chapter_set', 'manuscript', 'other')),
  origin text NOT NULL CONSTRAINT ck_documents_origin CHECK (origin IN ('uploaded', 'created')),
  title text NOT NULL
    CONSTRAINT ck_documents_title CHECK (length(btrim(title)) BETWEEN 1 AND 500),
  source_file_id uuid,
  parse_status text NOT NULL DEFAULT 'not_needed' CONSTRAINT ck_documents_parse_status
    CHECK (parse_status IN ('not_needed', 'queued', 'parsed', 'failed')),
  parse_error text,
  parse_warnings jsonb NOT NULL DEFAULT '{}',
  pages integer CONSTRAINT ck_documents_pages CHECK (pages > 0),
  used_ocr boolean NOT NULL DEFAULT false,
  confirmed_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_documents_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  CONSTRAINT ck_documents_source CHECK (origin <> 'uploaded' OR source_file_id IS NOT NULL),
  CONSTRAINT ck_documents_failed CHECK (parse_status <> 'failed' OR parse_error IS NOT NULL)
);
CREATE UNIQUE INDEX uq_documents_project_id_id ON documents (project_id, id);
-- One upload becomes one document, however often it is asked for.
CREATE UNIQUE INDEX uq_documents_p1 ON documents (project_id, source_file_id)
  WHERE source_file_id IS NOT NULL;
ALTER TABLE documents ADD CONSTRAINT fk_documents_source_file_id
  FOREIGN KEY (project_id, source_file_id) REFERENCES files (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;  -- Deleting a project may delete the file first.

-- A heading with the text under it, as it is being typed now.
CREATE TABLE document_sections (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_document_sections_project_id REFERENCES projects ON DELETE CASCADE,
  document_id uuid NOT NULL,
  heading text NOT NULL,
  level smallint NOT NULL
    CONSTRAINT ck_document_sections_level CHECK (level BETWEEN 1 AND 6),
  part text NOT NULL
    CONSTRAINT ck_document_sections_part CHECK (part IN ('front', 'body')),
  position integer NOT NULL,
  draft_content jsonb NOT NULL DEFAULT '[]',
  draft_text text NOT NULL DEFAULT '',
  current_version_id uuid,
  source_page integer,
  unsure boolean NOT NULL DEFAULT false,
  removed_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_document_sections_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_document_sections_project_id_id ON document_sections (project_id, id);
CREATE INDEX ix_document_sections_q1 ON document_sections (project_id, document_id, position);
ALTER TABLE document_sections ADD CONSTRAINT fk_document_sections_document_id
  FOREIGN KEY (project_id, document_id) REFERENCES documents (project_id, id) ON DELETE CASCADE;

-- One section as it was saved. Never changed.
CREATE TABLE section_versions (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_section_versions_project_id REFERENCES projects ON DELETE CASCADE,
  section_id uuid NOT NULL,
  number integer NOT NULL CONSTRAINT ck_section_versions_number CHECK (number > 0),
  heading text NOT NULL,
  level smallint NOT NULL,
  part text NOT NULL,
  content jsonb NOT NULL,
  content_text text NOT NULL,
  content_sha256 bytea NOT NULL
    CONSTRAINT ck_section_versions_content_sha256 CHECK (length(content_sha256) = 32),
  author_kind text NOT NULL CONSTRAINT ck_section_versions_author_kind
    CHECK (author_kind IN ('researcher', 'ai_accepted', 'import')),
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_section_versions_created_by REFERENCES users
);
CREATE UNIQUE INDEX uq_section_versions_project_id_id ON section_versions (project_id, id);
CREATE UNIQUE INDEX uq_section_versions_1 ON section_versions (project_id, section_id, number);
ALTER TABLE section_versions ADD CONSTRAINT fk_section_versions_section_id
  FOREIGN KEY (project_id, section_id) REFERENCES document_sections (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE document_sections ADD CONSTRAINT fk_document_sections_current_version_id
  FOREIGN KEY (project_id, current_version_id) REFERENCES section_versions (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;

-- The whole document as it was saved.
CREATE TABLE document_versions (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_document_versions_project_id REFERENCES projects ON DELETE CASCADE,
  document_id uuid NOT NULL,
  number integer NOT NULL CONSTRAINT ck_document_versions_number CHECK (number > 0),
  label text,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_document_versions_created_by REFERENCES users
);
CREATE UNIQUE INDEX uq_document_versions_project_id_id ON document_versions (project_id, id);
CREATE UNIQUE INDEX uq_document_versions_1 ON document_versions (project_id, document_id, number);
ALTER TABLE document_versions ADD CONSTRAINT fk_document_versions_document_id
  FOREIGN KEY (project_id, document_id) REFERENCES documents (project_id, id) ON DELETE CASCADE;

-- Sections that did not change are shared between versions, not copied.
CREATE TABLE document_version_sections (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_document_version_sections_project_id REFERENCES projects ON DELETE CASCADE,
  document_version_id uuid NOT NULL,
  section_version_id uuid NOT NULL,
  position integer NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_document_version_sections_project_id_id
  ON document_version_sections (project_id, id);
CREATE UNIQUE INDEX uq_document_version_sections_1
  ON document_version_sections (project_id, document_version_id, position);
CREATE INDEX ix_document_version_sections_q1
  ON document_version_sections (project_id, section_version_id);
ALTER TABLE document_version_sections
  ADD CONSTRAINT fk_document_version_sections_document_version_id
  FOREIGN KEY (project_id, document_version_id) REFERENCES document_versions (project_id, id)
  ON DELETE CASCADE,
  ADD CONSTRAINT fk_document_version_sections_section_version_id
  FOREIGN KEY (project_id, section_version_id) REFERENCES section_versions (project_id, id)
  ON DELETE CASCADE;

CREATE TRIGGER t1_touch BEFORE UPDATE ON documents
  FOR EACH ROW EXECUTE FUNCTION brains_touch();
CREATE TRIGGER t1_touch BEFORE UPDATE ON document_sections
  FOR EACH ROW EXECUTE FUNCTION brains_touch();
GRANT SELECT, INSERT, UPDATE ON documents, document_sections TO brains_app;
GRANT SELECT, INSERT ON section_versions, document_versions, document_version_sections
  TO brains_app;
""")
    for table in SAVED:
        op.execute(f"""
CREATE TRIGGER t0_freeze BEFORE UPDATE OR DELETE ON {table}
  FOR EACH ROW EXECUTE FUNCTION brains_freeze('*', '', '');
""")
    for table in TABLES:
        op.execute(f"""
GRANT SELECT, DELETE ON {table} TO brains_privacy;
ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
CREATE POLICY app_access ON {table} TO brains_app
  USING (project_id = (SELECT brains_project()))
  WITH CHECK (project_id = (SELECT brains_project()));
CREATE POLICY privacy_access ON {table} TO brains_privacy USING (true) WITH CHECK (true);
""")


def downgrade() -> None:
    link = "fk_document_sections_current_version_id"
    op.execute(f"ALTER TABLE document_sections DROP CONSTRAINT {link}")
    op.execute(f"DROP TABLE {', '.join(reversed(TABLES))}")
