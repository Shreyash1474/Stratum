"""Operator-owned synthetic benchmark records; no tenant-facing endpoints."""
from alembic import op
revision = "0013_evaluation_registry"
down_revision = "0012_workflow_trace"
branch_labels = None
depends_on = None

def upgrade():
    op.execute("""CREATE TABLE evaluation_datasets (
        id text PRIMARY KEY, checksum text NOT NULL, metadata jsonb NOT NULL,
        registered_at timestamptz NOT NULL DEFAULT now())""")
    op.execute("""CREATE TABLE evaluation_runs (
        id uuid PRIMARY KEY, dataset_id text NOT NULL REFERENCES evaluation_datasets(id),
        config jsonb NOT NULL, completion jsonb, status text NOT NULL CHECK(status IN ('running','paused','completed','cancelled','failed')),
        created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now())""")
    op.execute("""CREATE TABLE evaluation_attempts (
        run_id uuid NOT NULL REFERENCES evaluation_runs(id), case_id text NOT NULL,
        attempt integer NOT NULL, result jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY(run_id,case_id,attempt))""")
    op.execute("""CREATE TABLE evaluation_experiments (
        id uuid PRIMARY KEY, baseline uuid NOT NULL REFERENCES evaluation_runs(id),
        candidate uuid NOT NULL REFERENCES evaluation_runs(id), comparison jsonb NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now())""")

def downgrade():
    for name in ("evaluation_experiments","evaluation_attempts","evaluation_runs","evaluation_datasets"):
        op.execute("DROP TABLE "+name)
