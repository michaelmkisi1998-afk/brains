"""A tip for citations"""

from alembic import op

revision = "0019"
down_revision = "0018"


def upgrade() -> None:
    op.execute("""
INSERT INTO tips (id, text_en, position)
SELECT uuidv7(),
  'Every claim needs a source. Open the citation to see the exact passage.',
  coalesce(max(position), 0) + 1
FROM tips;
""")


def downgrade() -> None:
    op.execute("DELETE FROM tips WHERE text_en LIKE 'Every claim needs a source%'")
