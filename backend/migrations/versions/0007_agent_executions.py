from alembic import op
revision="0007_agent_executions"
down_revision="0006_provider_budgets"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""CREATE TABLE agent_executions (
      id uuid PRIMARY KEY, organization_id uuid NOT NULL, user_id uuid NOT NULL,
      request_key uuid NOT NULL, tool_name varchar(64) NOT NULL, action_digest char(64) NOT NULL,
      status varchar(24) NOT NULL CHECK (status IN ('awaiting_approval','ready','running','completed','failed','cancelled','rejected','expired')),
      approval_state varchar(24) NOT NULL CHECK (approval_state IN ('not_required','awaiting_approval','approved','rejected','expired','cancelled')),
      attempts integer NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 3),
      lease_token uuid, lease_until timestamptz,
      created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
      expires_at timestamptz NOT NULL DEFAULT now()+interval '15 minutes',
      error_code varchar(64), approved_at timestamptz,
      FOREIGN KEY (organization_id,user_id) REFERENCES memberships(organization_id,user_id) ON DELETE CASCADE,
      UNIQUE (organization_id,user_id,request_key)
    )""")
    op.execute("CREATE INDEX agent_executions_owner_expiry ON agent_executions(organization_id,user_id,expires_at)")

def downgrade():
    op.execute("DROP TABLE agent_executions")
