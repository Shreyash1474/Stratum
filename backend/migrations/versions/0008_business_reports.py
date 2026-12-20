from alembic import op
revision="0008_business_reports"
down_revision="0007_agent_executions"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""CREATE TABLE business_reports (
      id uuid PRIMARY KEY, organization_id uuid NOT NULL, user_id uuid NOT NULL,
      report_type varchar(40) NOT NULL, execution_id uuid NOT NULL,
      payload jsonb NOT NULL, vector_ids jsonb NOT NULL DEFAULT '[]'::jsonb,
      created_at timestamptz NOT NULL DEFAULT now(),
      expires_at timestamptz NOT NULL DEFAULT now()+interval '30 days',
      FOREIGN KEY (organization_id,user_id) REFERENCES memberships(organization_id,user_id) ON DELETE CASCADE,
      UNIQUE(organization_id,user_id,report_type,execution_id)
    )""")
    op.execute("""CREATE TABLE business_report_sources (
      report_id uuid NOT NULL REFERENCES business_reports(id) ON DELETE CASCADE,
      document_id uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
      version integer NOT NULL, sha256 char(64) NOT NULL,
      PRIMARY KEY(report_id,document_id)
    )""")
    op.execute("CREATE INDEX business_report_source_doc ON business_report_sources(document_id)")
    op.execute("CREATE INDEX business_report_owner ON business_reports(organization_id,user_id,created_at DESC)")
    op.execute("""CREATE FUNCTION purge_document_business_reports() RETURNS trigger LANGUAGE plpgsql AS $$
      BEGIN
        DELETE FROM business_reports WHERE id IN
          (SELECT report_id FROM business_report_sources WHERE document_id=OLD.id);
        RETURN OLD;
      END;
    $$""")
    op.execute("""CREATE TRIGGER purge_document_business_reports BEFORE DELETE ON documents
      FOR EACH ROW EXECUTE FUNCTION purge_document_business_reports()""")

def downgrade():
    op.execute("DROP TRIGGER purge_document_business_reports ON documents")
    op.execute("DROP FUNCTION purge_document_business_reports()")
    op.execute("DROP TABLE business_report_sources")
    op.execute("DROP TABLE business_reports")
