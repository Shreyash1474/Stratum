"""Keep only non-content operational traces of completed durable executions."""
from alembic import op

revision="0012_workflow_trace"
down_revision="0011_anomaly_reviews"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("ALTER TABLE agent_executions ADD COLUMN execution_trace jsonb")
    op.execute("CREATE INDEX agent_executions_owner_created ON agent_executions(organization_id,user_id,created_at DESC,id DESC)")

def downgrade():
    op.execute("DROP INDEX agent_executions_owner_created")
    op.execute("ALTER TABLE agent_executions DROP COLUMN execution_trace")
