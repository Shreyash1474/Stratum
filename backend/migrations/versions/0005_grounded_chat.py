from alembic import op
revision="0005_grounded_chat"
down_revision="0004_vector_index"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("ALTER TABLE organizations ADD COLUMN external_generation_allowed boolean NOT NULL DEFAULT false")
    op.execute("""CREATE TABLE conversations (
      id uuid PRIMARY KEY, organization_id uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
      user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE, title varchar(120) NOT NULL,
      created_at timestamptz NOT NULL DEFAULT now(),updated_at timestamptz NOT NULL DEFAULT now(),
      FOREIGN KEY(organization_id,user_id) REFERENCES memberships(organization_id,user_id) ON DELETE CASCADE)""")
    op.execute("""CREATE TABLE conversation_turns (
      id uuid PRIMARY KEY,conversation_id uuid NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
      question text NOT NULL,response jsonb NOT NULL,source_ids jsonb NOT NULL,
      created_at timestamptz NOT NULL DEFAULT now())""")
    op.execute("CREATE INDEX conversation_turns_history ON conversation_turns(conversation_id,created_at DESC)")
    op.execute("""CREATE TABLE chat_citations (
      id uuid PRIMARY KEY,turn_id uuid NOT NULL REFERENCES conversation_turns(id) ON DELETE CASCADE,
      citation jsonb NOT NULL)""")
    op.execute("""CREATE TABLE llm_daily_usage (
      day date PRIMARY KEY, requests integer NOT NULL CHECK(requests>=0))""")

def downgrade():
    for t in ("chat_citations","conversation_turns","conversations","llm_daily_usage"):op.execute("DROP TABLE "+t)
    op.execute("ALTER TABLE organizations DROP COLUMN external_generation_allowed")
