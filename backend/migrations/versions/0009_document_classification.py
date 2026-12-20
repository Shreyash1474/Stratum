from alembic import op

revision = "0009_document_classification"
down_revision = "0008_business_reports"
branch_labels = None
depends_on = None

def upgrade():
    op.execute("""CREATE TABLE document_classifications (
      document_id uuid PRIMARY KEY REFERENCES documents(id) ON DELETE CASCADE,
      generation integer NOT NULL DEFAULT 1,
      status varchar(20) NOT NULL CHECK(status IN ('pending','predicted','uncertain','failed')),
      predicted_category varchar(40), candidate_category varchar(40), margin double precision,
      model_version varchar(160), predicted_at timestamptz, truncated boolean NOT NULL DEFAULT false,
      manual_category varchar(40), reviewed_at timestamptz, reviewed_by uuid
    )""")

def downgrade():
    op.execute("DROP TABLE document_classifications")
