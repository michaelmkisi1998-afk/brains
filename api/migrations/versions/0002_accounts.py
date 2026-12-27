"""Accounts, sign-in sessions, one-time links, login records and recovery codes"""

from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.execute("""
-- One person's account. Closing it blanks the personal fields and keeps the row.
CREATE TABLE users (
  id uuid PRIMARY KEY,
  email text,
  password_hash text,
  full_name text,
  locale text NOT NULL DEFAULT 'en' CONSTRAINT ck_users_locale CHECK (locale IN ('en', 'sw')),
  status text NOT NULL DEFAULT 'active' CONSTRAINT ck_users_status
    CHECK (status IN ('active', 'banned', 'removed', 'closed')),
  is_admin boolean NOT NULL DEFAULT false,
  is_owner boolean NOT NULL DEFAULT false,
  email_verified_at timestamptz,
  totp_secret_enc bytea,
  totp_on_at timestamptz,
  totp_last_step integer,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  CONSTRAINT ck_users_has_email CHECK (status = 'closed' OR email IS NOT NULL),
  CONSTRAINT ck_users_email_lower CHECK (email = lower(email)),
  CONSTRAINT ck_users_owner_is_admin CHECK (is_admin OR NOT is_owner),
  CONSTRAINT ck_users_owner_is_active CHECK (status = 'active' OR NOT is_owner),
  CONSTRAINT ck_users_two_step CHECK (totp_on_at IS NULL OR totp_secret_enc IS NOT NULL)
);
CREATE UNIQUE INDEX uq_users_p1 ON users (email) WHERE email IS NOT NULL;
CREATE UNIQUE INDEX uq_users_p2 ON users (is_owner) WHERE is_owner;

-- A signed-in browser. Only a hash of the token is stored.
CREATE TABLE sessions (
  id uuid PRIMARY KEY,
  user_id uuid NOT NULL CONSTRAINT fk_sessions_user_id REFERENCES users ON DELETE CASCADE,
  token_hash bytea NOT NULL,
  expires_at timestamptz NOT NULL,
  revoked_at timestamptz,
  two_step_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_sessions_token_hash ON sessions (token_hash);
CREATE INDEX ix_sessions_user_id ON sessions (user_id);
CREATE INDEX ix_sessions_q1 ON sessions (expires_at);

-- Links for email checks and password resets.
CREATE TABLE one_time_tokens (
  id uuid PRIMARY KEY,
  user_id uuid NOT NULL CONSTRAINT fk_one_time_tokens_user_id REFERENCES users ON DELETE CASCADE,
  purpose text NOT NULL CONSTRAINT ck_one_time_tokens_purpose
    CHECK (purpose IN ('verify_email', 'reset_password')),
  token_hash bytea NOT NULL,
  expires_at timestamptz NOT NULL,
  used_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_one_time_tokens_token_hash ON one_time_tokens (token_hash);
CREATE INDEX ix_one_time_tokens_user_id ON one_time_tokens (user_id, created_at);

-- Every try to sign in or enter a two-step code. Never the password.
CREATE TABLE login_events (
  id uuid PRIMARY KEY,
  user_id uuid CONSTRAINT fk_login_events_user_id REFERENCES users,
  typed_email text,
  result text NOT NULL CONSTRAINT ck_login_events_result CHECK (result IN (
    'signed_in', 'wrong_password', 'slowed_down', 'not_verified', 'banned',
    'right_code', 'wrong_code', 'password_reset')),
  address text,
  user_agent text,
  request_id uuid,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_login_events_q1 ON login_events (typed_email, created_at);
CREATE INDEX ix_login_events_q2 ON login_events (address, created_at);
CREATE INDEX ix_login_events_q3 ON login_events (user_id, created_at);
CREATE INDEX ix_login_events_q4 ON login_events (created_at, id);

-- Printed codes for a lost phone. Each works once.
CREATE TABLE recovery_codes (
  id uuid PRIMARY KEY,
  user_id uuid NOT NULL CONSTRAINT fk_recovery_codes_user_id REFERENCES users ON DELETE CASCADE,
  code_hash bytea NOT NULL,
  used_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_recovery_codes_1 ON recovery_codes (user_id, code_hash);

CREATE TRIGGER t1_touch BEFORE UPDATE ON users
  FOR EACH ROW EXECUTE FUNCTION brains_touch();
CREATE TRIGGER t1_touch BEFORE UPDATE ON sessions
  FOR EACH ROW EXECUTE FUNCTION brains_touch();
CREATE TRIGGER t1_touch BEFORE UPDATE ON one_time_tokens
  FOR EACH ROW EXECUTE FUNCTION brains_touch();

-- The app can never make anyone an owner or an admin. The owner command does that.
GRANT SELECT ON users TO brains_app;
GRANT INSERT (id, email, password_hash, full_name, locale) ON users TO brains_app;
GRANT UPDATE (email, password_hash, full_name, locale, status, email_verified_at,
  totp_secret_enc, totp_on_at, totp_last_step) ON users TO brains_app;
GRANT SELECT, INSERT, UPDATE ON sessions, one_time_tokens TO brains_app;
GRANT SELECT, INSERT ON login_events TO brains_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON recovery_codes TO brains_app;
GRANT SELECT ON users TO brains_privacy;
GRANT UPDATE (email, password_hash, full_name, status, email_verified_at,
  totp_secret_enc, totp_on_at, totp_last_step) ON users TO brains_privacy;
GRANT SELECT, DELETE ON sessions, one_time_tokens, login_events, recovery_codes TO brains_privacy;
""")


def downgrade() -> None:
    op.execute("DROP TABLE recovery_codes, login_events, one_time_tokens, sessions, users")
