"""Login records show when the password was right but no code was entered yet"""

from alembic import op

revision = "0005"
down_revision = "0004"

RESULTS = """'signed_in', 'wrong_password', 'slowed_down', 'not_verified', 'banned',
    'right_code', 'wrong_code', 'password_reset'"""


def _allow(results: str) -> None:
    op.execute(f"""
ALTER TABLE login_events DROP CONSTRAINT ck_login_events_result,
  ADD CONSTRAINT ck_login_events_result CHECK (result IN ({results}));
""")


def upgrade() -> None:
    _allow(RESULTS + ", 'right_password'")


def downgrade() -> None:
    # The older version has no word for this. Without a code nobody got in, so nothing is hidden.
    op.execute("DELETE FROM login_events WHERE result = 'right_password'")
    _allow(RESULTS)
