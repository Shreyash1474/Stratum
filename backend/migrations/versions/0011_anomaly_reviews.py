from alembic import op

revision="0011_anomaly_reviews"
down_revision="0010_document_entities"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""CREATE TABLE anomaly_reviews(
        document_id uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
        document_version integer NOT NULL,
        model_version varchar(160) NOT NULL,
        source_row integer NOT NULL CHECK(source_row>=2),
        status varchar(30) NOT NULL CHECK(status IN ('pending_review','reviewed','expected_variation','requires_investigation','resolved')),
        reviewed_by uuid NOT NULL REFERENCES users(id),
        reviewed_at timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY(document_id,document_version,model_version,source_row)
    )""")
def downgrade():
    op.execute("DROP TABLE anomaly_reviews")
