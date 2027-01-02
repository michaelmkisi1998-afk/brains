"""Field work: operators, their phones, and the records that they send"""

from alembic import op

revision = "0021"
down_revision = "0020"

CHANGING = ("enumerators", "form_assignments", "submission_media")
ADDED = ("submissions", "submission_identifiers", "submission_sync_events", "submission_reviews")
TABLES = (*CHANGING, *ADDED)

GUARD = """
CREATE OR REPLACE FUNCTION brains_guard_users() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
  boss boolean;
BEGIN
  IF current_user = 'brains_app' AND (NEW.status, NEW.is_admin, NEW.banned_at, NEW.removed_at)
      IS DISTINCT FROM (OLD.status, OLD.is_admin, OLD.banned_at, OLD.removed_at) THEN
    SELECT is_owner INTO boss FROM users
      WHERE id = brains_user() AND is_admin AND status = 'active' AND id <> NEW.id;
    IF boss IS NULL OR NEW.status = 'closed' OR OLD.status = 'closed' OR (NOT boss AND (
        OLD.is_admin OR NEW.is_admin OR NEW.removed_at IS DISTINCT FROM OLD.removed_at)) THEN
      RAISE insufficient_privilege USING MESSAGE = 'permission denied for this account';
    END IF;
  ELSIF current_user = 'brains_privacy' THEN
    -- It can only blank what belongs to a person, never put something else there.
    IF {may_blank} OR NEW.status <> 'closed' OR num_nonnulls(NEW.email,
        NEW.password_hash, NEW.full_name, NEW.totp_secret_enc, NEW.ban_reason) > 0 THEN
      RAISE insufficient_privilege USING MESSAGE = 'permission denied: this role only blanks';
    END IF;
  END IF;
  RETURN NEW;
END $$;
"""


def upgrade() -> None:
    op.execute("""
-- An operator is an account of one study, with no email and no password.
ALTER TABLE users
  ADD kind text NOT NULL DEFAULT 'person'
    CONSTRAINT ck_users_kind CHECK (kind IN ('person', 'operator')),
  DROP CONSTRAINT ck_users_has_email,
  ADD CONSTRAINT ck_users_has_email
    CHECK (status = 'closed' OR (email IS NOT NULL) = (kind = 'person')),
  ADD CONSTRAINT ck_users_operator
    CHECK (kind = 'person' OR (password_hash IS NULL AND NOT is_admin));
GRANT INSERT (kind) ON users TO brains_app;

-- A phone that joined with a code.
CREATE TABLE devices (
  id uuid PRIMARY KEY,
  user_id uuid NOT NULL CONSTRAINT fk_devices_user_id REFERENCES users ON DELETE CASCADE,
  platform text NOT NULL
    CONSTRAINT ck_devices_platform CHECK (platform IN ('android', 'ios')),
  app_version text,
  last_seen_at timestamptz NOT NULL DEFAULT now(),
  revoked_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE INDEX ix_devices_user_id ON devices (user_id);
CREATE TRIGGER t1_touch BEFORE UPDATE ON devices FOR EACH ROW EXECUTE FUNCTION brains_touch();
GRANT SELECT, INSERT, UPDATE ON devices TO brains_app;
GRANT SELECT, DELETE ON devices TO brains_privacy;

-- A session with a phone opens /sync and nothing else. One without never opens /sync.
ALTER TABLE sessions ADD device_id uuid
  CONSTRAINT fk_sessions_device_id REFERENCES devices ON DELETE CASCADE;
CREATE INDEX ix_sessions_device_id ON sessions (device_id);
ALTER TABLE one_time_tokens DROP CONSTRAINT ck_one_time_tokens_purpose,
  ADD CONSTRAINT ck_one_time_tokens_purpose
    CHECK (purpose IN ('verify_email', 'reset_password', 'join_phone'));

-- What a phone recorded. One file for each place it is used, so nobody learns what others sent.
ALTER TABLE files DROP CONSTRAINT ck_files_kind, ADD CONSTRAINT ck_files_kind CHECK (kind IN (
    'upload', 'original', 'dataset', 'script', 'run_folder', 'run_output', 'media', 'transcript',
    'export', 'report', 'field')),
  DROP CONSTRAINT ck_files_clean_place, ADD CONSTRAINT ck_files_clean_place CHECK (
    status <> 'clean' OR (storage_key NOT LIKE 'waiting/%'
      AND (kind NOT IN ('original', 'media', 'export', 'field')
        OR storage_key = 'files/' || project_id || '/' || id)));
DROP INDEX uq_files_p1;
CREATE UNIQUE INDEX uq_files_p1 ON files (project_id, kind, sha256)
  WHERE status IN ('waiting', 'scanning', 'clean') AND kind <> 'field';
CREATE INDEX ix_files_p1 ON files (project_id, created_by)
  WHERE kind = 'field' AND status IN ('waiting', 'scanning');

-- So that a record can name its form and its version, and the two always fit.
CREATE UNIQUE INDEX uq_instrument_versions_2
  ON instrument_versions (project_id, instrument_id, id);

-- A person who collects data for one study.
CREATE TABLE enumerators (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_enumerators_project_id REFERENCES projects ON DELETE CASCADE,
  user_id uuid NOT NULL CONSTRAINT fk_enumerators_user_id REFERENCES users,
  display_name text NOT NULL
    CONSTRAINT ck_enumerators_display_name CHECK (length(btrim(display_name)) BETWEEN 1 AND 200),
  joined_at timestamptz,
  revoked_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_enumerators_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_enumerators_project_id_id ON enumerators (project_id, id);
CREATE UNIQUE INDEX uq_enumerators_1 ON enumerators (user_id);

-- Which form version an operator has. An ended one is kept, because its records still count.
CREATE TABLE form_assignments (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_form_assignments_project_id REFERENCES projects ON DELETE CASCADE,
  enumerator_id uuid NOT NULL,
  instrument_id uuid NOT NULL,
  instrument_version_id uuid NOT NULL,
  target_count integer
    CONSTRAINT ck_form_assignments_target_count CHECK (target_count > 0),
  ended_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_form_assignments_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_form_assignments_project_id_id ON form_assignments (project_id, id);
CREATE UNIQUE INDEX uq_form_assignments_1
  ON form_assignments (enumerator_id, instrument_version_id);
CREATE UNIQUE INDEX uq_form_assignments_p1 ON form_assignments (enumerator_id, instrument_id)
  WHERE ended_at IS NULL;

-- One raw record from the field. Only what the researcher decided about it can still change.
CREATE TABLE submissions (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_submissions_project_id REFERENCES projects ON DELETE CASCADE,
  copy_of uuid,
  instrument_id uuid NOT NULL,
  instrument_version_id uuid NOT NULL,
  enumerator_id uuid NOT NULL,
  device_id uuid NOT NULL CONSTRAINT fk_submissions_device_id REFERENCES devices,
  record_number text,
  answers jsonb NOT NULL,
  consent_given boolean,
  validation_flags jsonb NOT NULL DEFAULT '[]',
  sent_mark bytea NOT NULL CONSTRAINT ck_submissions_sent_mark CHECK (length(sent_mark) = 32),
  sent_text_enc bytea,
  sent_after_revocation boolean NOT NULL DEFAULT false,
  app_version text,
  started_at timestamptz,
  completed_at timestamptz,
  state text NOT NULL DEFAULT 'new' CONSTRAINT ck_submissions_state
    CHECK (state IN ('new', 'review', 'conflict', 'accepted', 'flagged', 'set_aside')),
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_submissions_created_by REFERENCES users,
  CONSTRAINT ck_submissions_refusal CHECK (consent_given IS DISTINCT FROM false
    OR (answers = '{}' AND record_number IS NULL AND sent_text_enc IS NULL))
);
CREATE UNIQUE INDEX uq_submissions_project_id_id ON submissions (project_id, id);
CREATE UNIQUE INDEX uq_submissions_p1 ON submissions (copy_of, sent_mark)
  WHERE copy_of IS NOT NULL;
CREATE INDEX ix_submissions_device_id ON submissions (device_id);
CREATE INDEX ix_submissions_q1 ON submissions (project_id, created_at, id);
CREATE INDEX ix_submissions_q2 ON submissions (project_id, instrument_id, created_at, id);
CREATE INDEX ix_submissions_q3 ON submissions (project_id, enumerator_id, created_at, id);
CREATE INDEX ix_submissions_q4 ON submissions (project_id, state, created_at, id);
CREATE INDEX ix_submissions_p2 ON submissions (project_id, instrument_id, record_number)
  WHERE record_number IS NOT NULL;

-- Names, phone numbers and similar answers, encrypted and kept apart.
CREATE TABLE submission_identifiers (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_submission_identifiers_project_id REFERENCES projects ON DELETE CASCADE,
  submission_id uuid NOT NULL,
  question_id uuid NOT NULL,
  value_enc bytea NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_submission_identifiers_created_by REFERENCES users
);
CREATE UNIQUE INDEX uq_submission_identifiers_project_id_id
  ON submission_identifiers (project_id, id);
CREATE UNIQUE INDEX uq_submission_identifiers_1
  ON submission_identifiers (submission_id, question_id);
CREATE INDEX ix_submission_identifiers_question_id ON submission_identifiers (question_id);

-- The photos, sound and files that a record names. The file is there once it has arrived.
CREATE TABLE submission_media (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_submission_media_project_id REFERENCES projects ON DELETE CASCADE,
  submission_id uuid NOT NULL,
  question_id uuid NOT NULL,
  sha256 bytea NOT NULL CONSTRAINT ck_submission_media_sha256 CHECK (length(sha256) = 32),
  file_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_submission_media_created_by REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_submission_media_project_id_id ON submission_media (project_id, id);
CREATE UNIQUE INDEX uq_submission_media_1
  ON submission_media (submission_id, question_id, sha256);
CREATE INDEX ix_submission_media_question_id ON submission_media (question_id);
CREATE INDEX ix_submission_media_file_id ON submission_media (file_id);

-- What came of each record that a phone sent. The same thing sent again adds one line, not many.
CREATE TABLE submission_sync_events (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_submission_sync_events_project_id REFERENCES projects ON DELETE CASCADE,
  submission_id uuid,  -- No link: a refused record has no row.
  enumerator_id uuid NOT NULL,
  device_id uuid NOT NULL CONSTRAINT fk_submission_sync_events_device_id REFERENCES devices,
  outcome text NOT NULL CONSTRAINT ck_submission_sync_events_outcome
    CHECK (outcome IN ('accepted', 'repeated', 'conflict', 'refused')),
  reason text,
  sent_mark bytea,
  sent_bytes integer NOT NULL
    CONSTRAINT ck_submission_sync_events_sent_bytes CHECK (sent_bytes >= 0),
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_submission_sync_events_created_by REFERENCES users,
  CONSTRAINT ck_submission_sync_events_reason CHECK ((outcome = 'refused') = (reason IS NOT NULL))
);
CREATE UNIQUE INDEX uq_submission_sync_events_project_id_id
  ON submission_sync_events (project_id, id);
CREATE UNIQUE INDEX uq_submission_sync_events_1 ON submission_sync_events
  (enumerator_id, submission_id, outcome, sent_mark) NULLS NOT DISTINCT;
CREATE INDEX ix_submission_sync_events_device_id ON submission_sync_events (device_id);
CREATE INDEX ix_submission_sync_events_q1 ON submission_sync_events (enumerator_id, created_at);

-- What the researcher decided about a record, and why. The newest one counts.
CREATE TABLE submission_reviews (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL
    CONSTRAINT fk_submission_reviews_project_id REFERENCES projects ON DELETE CASCADE,
  submission_id uuid NOT NULL,
  decision text NOT NULL CONSTRAINT ck_submission_reviews_decision
    CHECK (decision IN ('accepted', 'flagged', 'set_aside')),
  reason text NOT NULL
    CONSTRAINT ck_submission_reviews_reason CHECK (length(btrim(reason)) BETWEEN 1 AND 1000),
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid CONSTRAINT fk_submission_reviews_created_by REFERENCES users
);
CREATE UNIQUE INDEX uq_submission_reviews_project_id_id ON submission_reviews (project_id, id);
CREATE INDEX ix_submission_reviews_q1 ON submission_reviews (submission_id, id);

ALTER TABLE form_assignments ADD CONSTRAINT fk_form_assignments_enumerator_id
  FOREIGN KEY (project_id, enumerator_id) REFERENCES enumerators (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE submissions
  ADD CONSTRAINT fk_submissions_enumerator_id
    FOREIGN KEY (project_id, enumerator_id) REFERENCES enumerators (project_id, id)
    ON DELETE CASCADE,
  ADD CONSTRAINT fk_submissions_copy_of
    FOREIGN KEY (project_id, copy_of) REFERENCES submissions (project_id, id) ON DELETE CASCADE;
ALTER TABLE submission_sync_events ADD CONSTRAINT fk_submission_sync_events_enumerator_id
  FOREIGN KEY (project_id, enumerator_id) REFERENCES enumerators (project_id, id)
  ON DELETE CASCADE;
ALTER TABLE submission_media ADD CONSTRAINT fk_submission_media_file_id
  FOREIGN KEY (project_id, file_id) REFERENCES files (project_id, id)
  DEFERRABLE INITIALLY DEFERRED;  -- Deleting a project may delete the file first.
""")
    op.execute(GUARD.format(may_blank="(OLD.status <> 'removed' AND OLD.kind <> 'operator')"))
    for table in ("form_assignments", "submissions"):
        op.execute(f"""
ALTER TABLE {table} ADD CONSTRAINT fk_{table}_instrument_version_id
  FOREIGN KEY (project_id, instrument_id, instrument_version_id)
  REFERENCES instrument_versions (project_id, instrument_id, id) ON DELETE CASCADE;
""")
    for table in ("submission_identifiers", "submission_media", "submission_reviews"):
        op.execute(f"""
ALTER TABLE {table} ADD CONSTRAINT fk_{table}_submission_id
  FOREIGN KEY (project_id, submission_id) REFERENCES submissions (project_id, id)
  ON DELETE CASCADE;
""")
    for table in ("submission_identifiers", "submission_media"):
        op.execute(f"""
ALTER TABLE {table} ADD CONSTRAINT fk_{table}_question_id
  FOREIGN KEY (project_id, question_id) REFERENCES instrument_questions (project_id, id)
  ON DELETE CASCADE;
""")
    for table in CHANGING:
        op.execute(f"""
CREATE TRIGGER t1_touch BEFORE UPDATE ON {table} FOR EACH ROW EXECUTE FUNCTION brains_touch();
GRANT SELECT, INSERT, UPDATE ON {table} TO brains_app;
GRANT SELECT ON {table} TO brains_viewer;
""")
    # What may still change in a row that is otherwise final.
    for table, free in (
        *((name, "") for name in ADDED if name != "submissions"),
        *(("submissions", "state"), ("submission_media", "file_id")),
    ):
        op.execute(f"""
CREATE TRIGGER t0_freeze BEFORE UPDATE OR DELETE ON {table} FOR EACH ROW
  EXECUTE FUNCTION brains_freeze('*', '', '{free}');
""")
    op.execute("""
GRANT SELECT, INSERT ON submissions, submission_identifiers, submission_sync_events,
  submission_reviews TO brains_app;
GRANT UPDATE (state) ON submissions TO brains_app;
-- The owner's look never gets submission_identifiers, nor the text as it was sent, which holds
-- the same names.
GRANT SELECT ON submission_sync_events, submission_reviews TO brains_viewer;
GRANT SELECT (id, project_id, copy_of, instrument_id, instrument_version_id, enumerator_id,
  device_id, record_number, answers, consent_given, validation_flags, sent_mark,
  sent_after_revocation, app_version, started_at, completed_at, state, created_at, created_by)
  ON submissions TO brains_viewer;
""")
    for table in TABLES:
        own = " OR user_id = (SELECT brains_user())" if table == "enumerators" else ""
        op.execute(f"""
GRANT SELECT, DELETE ON {table} TO brains_privacy;
ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
CREATE POLICY app_access ON {table} TO brains_app
  USING (project_id = (SELECT brains_project()){own})
  WITH CHECK (project_id = (SELECT brains_project()));
CREATE POLICY privacy_access ON {table} TO brains_privacy USING (true) WITH CHECK (true);
""")
        if table != "submission_identifiers":
            op.execute(f"""
CREATE POLICY viewer_access ON {table} FOR SELECT TO brains_viewer
  USING (project_id = (SELECT brains_project()));
""")
    op.execute("""
-- Deleting an operator for good takes the name out of the study, and can put nothing else there.
GRANT UPDATE (display_name) ON enumerators TO brains_privacy;
CREATE POLICY privacy_blanks ON enumerators AS RESTRICTIVE FOR UPDATE TO brains_privacy
  USING (true) WITH CHECK (display_name = 'Removed operator');
""")


def downgrade() -> None:
    op.execute(f"DROP TABLE {', '.join(reversed(TABLES))}")
    op.execute(GUARD.format(may_blank="OLD.status <> 'removed'"))
    op.execute("""
DROP INDEX uq_instrument_versions_2;
ALTER TABLE files DISABLE TRIGGER t0_freeze;
DELETE FROM files WHERE kind = 'field';
ALTER TABLE files ENABLE TRIGGER t0_freeze;
DROP INDEX ix_files_p1;
DROP INDEX uq_files_p1;
CREATE UNIQUE INDEX uq_files_p1 ON files (project_id, kind, sha256)
  WHERE status IN ('waiting', 'scanning', 'clean');
ALTER TABLE files DROP CONSTRAINT ck_files_clean_place, ADD CONSTRAINT ck_files_clean_place CHECK (
  status <> 'clean' OR (storage_key NOT LIKE 'waiting/%'
    AND (kind NOT IN ('original', 'media', 'export')
      OR storage_key = 'files/' || project_id || '/' || id))),
  DROP CONSTRAINT ck_files_kind, ADD CONSTRAINT ck_files_kind CHECK (kind IN (
    'upload', 'original', 'dataset', 'script', 'run_folder', 'run_output', 'media', 'transcript',
    'export', 'report'));
DELETE FROM one_time_tokens WHERE purpose = 'join_phone';
ALTER TABLE one_time_tokens DROP CONSTRAINT ck_one_time_tokens_purpose,
  ADD CONSTRAINT ck_one_time_tokens_purpose CHECK (purpose IN ('verify_email', 'reset_password'));
DELETE FROM sessions WHERE device_id IS NOT NULL;
ALTER TABLE sessions DROP device_id;
DROP TABLE devices;
DELETE FROM users WHERE kind = 'operator';
ALTER TABLE users DROP CONSTRAINT ck_users_operator, DROP CONSTRAINT ck_users_has_email, DROP kind,
  ADD CONSTRAINT ck_users_has_email CHECK (status = 'closed' OR email IS NOT NULL);
""")
