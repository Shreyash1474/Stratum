from alembic import op
revision="0006_provider_budgets"
down_revision="0005_grounded_chat"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""CREATE TABLE llm_provider_daily_usage (
      day date NOT NULL, provider varchar(32) NOT NULL, requests integer NOT NULL CHECK(requests>=0),
      PRIMARY KEY(day,provider))""")
    # The verified pre-migration Stratum deployment used Gemini. Preserve its full legacy usage conservatively.
    op.execute("""INSERT INTO llm_provider_daily_usage(day,provider,requests)
      SELECT day,'gemini',requests FROM llm_daily_usage""")

def downgrade():
    # Preserve all provider attempts conservatively in the legacy shared ledger before removal.
    op.execute("""INSERT INTO llm_daily_usage(day,requests)
      SELECT day,sum(requests)::integer FROM llm_provider_daily_usage GROUP BY day
      ON CONFLICT(day) DO UPDATE SET requests=greatest(llm_daily_usage.requests,excluded.requests)""")
    op.execute("DROP TABLE llm_provider_daily_usage")
