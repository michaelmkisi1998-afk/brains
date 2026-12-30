"""What each AI call cost, and the monthly limits"""

from alembic import op

revision = "0014"
down_revision = "0013"


def upgrade() -> None:
    op.execute("""
-- One line for each call. It holds IDs and costs, never the words.
CREATE TABLE ai_calls (
  id uuid PRIMARY KEY,
  -- A deleted project or person must not make the month look cheaper than it was.
  project_id uuid CONSTRAINT fk_ai_calls_project_id REFERENCES projects ON DELETE SET NULL,
  user_id uuid CONSTRAINT fk_ai_calls_user_id REFERENCES users,
  job_id uuid CONSTRAINT fk_ai_calls_job_id REFERENCES jobs ON DELETE SET NULL,
  task text NOT NULL,
  prompt_version text NOT NULL,
  model text NOT NULL,
  context_ids jsonb NOT NULL DEFAULT '[]',
  input_tokens integer NOT NULL DEFAULT 0,
  cached_tokens integer NOT NULL DEFAULT 0,
  output_tokens integer NOT NULL DEFAULT 0,
  -- While a call runs, this is the most it could cost, so that two at once cannot pass a limit.
  cost_usd numeric(12, 6) NOT NULL DEFAULT 0
    CONSTRAINT ck_ai_calls_cost_usd CHECK (cost_usd >= 0),
  outcome text NOT NULL CONSTRAINT ck_ai_calls_outcome CHECK (outcome IN
    ('running', 'ok', 'invalid', 'refused', 'cut_off', 'error', 'stopped', 'over_budget')),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_ai_calls_project_id ON ai_calls (project_id);
CREATE INDEX ix_ai_calls_job_id ON ai_calls (job_id);
CREATE INDEX ix_ai_calls_q1 ON ai_calls (user_id, created_at);
CREATE INDEX ix_ai_calls_q2 ON ai_calls (created_at);

-- Monthly limits. "app" is everyone together. "account" is for each person, or for one of them.
CREATE TABLE ai_budgets (
  id uuid PRIMARY KEY,
  scope text NOT NULL CONSTRAINT ck_ai_budgets_scope CHECK (scope IN ('app', 'account')),
  user_id uuid CONSTRAINT fk_ai_budgets_user_id REFERENCES users ON DELETE CASCADE,
  monthly_limit_usd numeric(10, 2) NOT NULL CONSTRAINT ck_ai_budgets_monthly_limit_usd
    CHECK (monthly_limit_usd BETWEEN 0 AND 100000),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  CONSTRAINT ck_ai_budgets_app CHECK (scope = 'account' OR user_id IS NULL)
);
CREATE UNIQUE INDEX uq_ai_budgets_1 ON ai_budgets (scope, user_id) NULLS NOT DISTINCT;
CREATE TRIGGER t1_touch BEFORE UPDATE ON ai_budgets
  FOR EACH ROW EXECUTE FUNCTION brains_touch();

GRANT SELECT, INSERT ON ai_calls TO brains_app;
GRANT UPDATE (model, input_tokens, cached_tokens, output_tokens, cost_usd, outcome)
  ON ai_calls TO brains_app;
GRANT SELECT, INSERT, UPDATE ON ai_budgets TO brains_app;
GRANT SELECT, DELETE ON ai_budgets TO brains_privacy;
""")


def downgrade() -> None:
    op.execute("DROP TABLE ai_budgets, ai_calls")
