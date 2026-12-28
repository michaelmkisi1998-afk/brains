"""Ban, remove and undo. The database itself refuses what an admin may not do."""

from alembic import op

revision = "0011"
down_revision = "0010"


def upgrade() -> None:
    op.execute("""
-- A removed person may also be banned. Undoing the removal then brings the ban back.
ALTER TABLE users
  ADD banned_at timestamptz,
  ADD banned_by uuid CONSTRAINT fk_users_banned_by REFERENCES users,
  ADD ban_reason text,
  ADD ban_reason_shown boolean NOT NULL DEFAULT false,
  ADD removed_at timestamptz,
  ADD removed_by uuid CONSTRAINT fk_users_removed_by REFERENCES users;
UPDATE users SET banned_at = updated_at WHERE status = 'banned';
UPDATE users SET removed_at = updated_at WHERE status = 'removed';
ALTER TABLE users ADD CONSTRAINT ck_users_held CHECK (status = 'closed' OR status = CASE
  WHEN removed_at IS NOT NULL THEN 'removed' WHEN banned_at IS NOT NULL THEN 'banned'
  ELSE 'active' END);

ALTER TABLE sessions ADD last_seen_at timestamptz NOT NULL DEFAULT now();

-- A random number kept by the browser. It says nothing about the device or the person.
ALTER TABLE login_events ADD device_hash bytea;
CREATE TABLE blocked_devices (
  id uuid PRIMARY KEY,
  user_id uuid NOT NULL CONSTRAINT fk_blocked_devices_user_id REFERENCES users ON DELETE CASCADE,
  device_hash bytea NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_blocked_devices_1 ON blocked_devices (user_id, device_hash);
CREATE INDEX ix_blocked_devices_q1 ON blocked_devices (device_hash);

-- Why an admin did something. Apart from the activity log, which keeps no words about people and
-- can never be changed, so that these can go when the person's account does.
CREATE TABLE admin_reasons (
  id uuid PRIMARY KEY,
  user_id uuid NOT NULL CONSTRAINT fk_admin_reasons_user_id REFERENCES users ON DELETE CASCADE,
  reason text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_admin_reasons_user_id ON admin_reasons (user_id);
CREATE INDEX ix_audit_events_q3 ON audit_events (created_at, id) WHERE actor_kind = 'admin';

CREATE FUNCTION brains_guard_users() RETURNS trigger LANGUAGE plpgsql AS $$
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
    IF OLD.status <> 'removed' OR NEW.status <> 'closed' OR num_nonnulls(NEW.email,
        NEW.password_hash, NEW.full_name, NEW.totp_secret_enc, NEW.ban_reason) > 0 THEN
      RAISE insufficient_privilege USING MESSAGE = 'permission denied: this role only blanks';
    END IF;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER t0_guard BEFORE UPDATE ON users
  FOR EACH ROW EXECUTE FUNCTION brains_guard_users();

GRANT UPDATE (is_admin, banned_at, banned_by, ban_reason, ban_reason_shown, removed_at, removed_by)
  ON users TO brains_app;
GRANT UPDATE (ban_reason) ON users TO brains_privacy;
GRANT SELECT, INSERT, DELETE ON blocked_devices TO brains_app;
GRANT SELECT, INSERT ON admin_reasons TO brains_app;
GRANT SELECT, DELETE ON blocked_devices, admin_reasons TO brains_privacy;
GRANT SELECT (created_at) ON audit_events TO brains_privacy; -- Read back after each new line.
""")


def downgrade() -> None:
    op.execute("""
REVOKE UPDATE (is_admin) ON users FROM brains_app;
REVOKE SELECT (created_at) ON audit_events FROM brains_privacy;
DROP TRIGGER t0_guard ON users;
DROP FUNCTION brains_guard_users();
DROP INDEX ix_audit_events_q3;
DROP TABLE admin_reasons, blocked_devices;
ALTER TABLE login_events DROP device_hash;
ALTER TABLE sessions DROP last_seen_at;
ALTER TABLE users DROP CONSTRAINT ck_users_held, DROP banned_at, DROP banned_by, DROP ban_reason,
  DROP ban_reason_shown, DROP removed_at, DROP removed_by;
""")
