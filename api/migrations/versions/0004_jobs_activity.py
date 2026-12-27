"""Background jobs, repeated requests, proof of activity and errors"""

from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    op.execute("""
-- Background work and its progress. Redis carries only the ID.
CREATE TABLE jobs (
  id uuid PRIMARY KEY,
  project_id uuid CONSTRAINT fk_jobs_project_id REFERENCES projects ON DELETE CASCADE,
  user_id uuid CONSTRAINT fk_jobs_user_id REFERENCES users,
  kind text NOT NULL,
  queue text NOT NULL CONSTRAINT ck_jobs_queue CHECK (queue IN ('quick', 'slow')),
  status text NOT NULL DEFAULT 'queued' CONSTRAINT ck_jobs_status
    CHECK (status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled')),
  dedupe_key text,
  input jsonb NOT NULL DEFAULT '{}',
  progress smallint NOT NULL DEFAULT 0
    CONSTRAINT ck_jobs_progress CHECK (progress BETWEEN 0 AND 100),
  attempts smallint NOT NULL DEFAULT 0,
  max_attempts smallint NOT NULL DEFAULT 3,
  not_before timestamptz,
  heartbeat_at timestamptz,
  started_at timestamptz,
  finished_at timestamptz,
  error_type text,
  error_detail text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  CONSTRAINT ck_jobs_finished
    CHECK ((status IN ('succeeded', 'failed', 'cancelled')) = (finished_at IS NOT NULL))
);
CREATE INDEX ix_jobs_q1 ON jobs (project_id, created_at);
CREATE INDEX ix_jobs_p1 ON jobs (created_at) WHERE status IN ('queued', 'running');
CREATE UNIQUE INDEX uq_jobs_p1 ON jobs (dedupe_key)
  WHERE dedupe_key IS NOT NULL AND status IN ('queued', 'running');

CREATE TABLE idempotency_keys (
  id uuid PRIMARY KEY,
  user_id uuid NOT NULL CONSTRAINT fk_idempotency_keys_user_id REFERENCES users ON DELETE CASCADE,
  route text NOT NULL,
  key text NOT NULL,
  request_sha256 bytea NOT NULL,
  made_id uuid NOT NULL,
  expires_at timestamptz NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_idempotency_keys_1 ON idempotency_keys (user_id, route, key);
CREATE INDEX ix_idempotency_keys_q1 ON idempotency_keys (expires_at);

-- No links to other tables: the proof must outlive what it describes.
CREATE TABLE audit_events (
  id uuid PRIMARY KEY,
  project_id uuid,
  actor_user_id uuid,
  actor_kind text NOT NULL CONSTRAINT ck_audit_events_actor_kind
    CHECK (actor_kind IN ('user', 'system', 'ai', 'admin')),
  action text NOT NULL,
  target_kind text,
  target_id uuid,
  details jsonb NOT NULL DEFAULT '{}',
  request_id uuid,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_audit_events_q1 ON audit_events (project_id, created_at);
CREATE INDEX ix_audit_events_q2 ON audit_events (actor_user_id, created_at);

CREATE TABLE error_events (
  id uuid PRIMARY KEY,
  request_id uuid,
  source text NOT NULL CONSTRAINT ck_error_events_source
    CHECK (source IN ('web', 'api', 'worker', 'sandbox', 'mobile')),
  error_type text NOT NULL,
  message text NOT NULL,
  fingerprint text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_error_events_q1 ON error_events (created_at);
CREATE INDEX ix_error_events_q2 ON error_events (fingerprint, created_at);

CREATE TRIGGER t1_touch BEFORE UPDATE ON jobs
  FOR EACH ROW EXECUTE FUNCTION brains_touch();

GRANT SELECT, INSERT, UPDATE ON jobs TO brains_app;
GRANT SELECT, INSERT, DELETE ON idempotency_keys TO brains_app;
GRANT SELECT, INSERT ON audit_events, error_events TO brains_app;
GRANT SELECT, DELETE ON jobs, idempotency_keys, error_events TO brains_privacy;
GRANT INSERT ON audit_events TO brains_privacy;
""")


def downgrade() -> None:
    op.execute("DROP TABLE error_events, audit_events, idempotency_keys, jobs")
