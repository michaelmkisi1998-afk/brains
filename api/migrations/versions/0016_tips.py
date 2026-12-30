"""Tips for the research check, the map, solutions and supervisor comments"""

from alembic import op

revision = "0016"
down_revision = "0015"


def upgrade() -> None:
    op.execute("""
INSERT INTO tips (id, text_en, position)
SELECT uuidv7(), new.words, last.position + new.place
FROM (SELECT coalesce(max(position), 0) AS position FROM tips) AS last,
  (VALUES
    (1, 'Run Recon before your supervisor reads it. Finding a weak point yourself hurts less.'),
    (2, 'A broken line on the Operation Map means two parts of your research do not match.'),
    (3, 'Nothing in your work changes until you give the green light.'),
    (4, 'Paste your supervisor''s comments into Orders so that none is forgotten.')
  ) AS new (place, words);
""")


def downgrade() -> None:
    op.execute("""
DELETE FROM tips WHERE text_en LIKE 'Run Recon before%'
  OR text_en LIKE 'A broken line on the Operation Map%'
  OR text_en LIKE 'Nothing in your work changes until%'
  OR text_en LIKE 'Paste your supervisor''s comments%';
""")
