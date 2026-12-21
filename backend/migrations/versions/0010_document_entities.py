from alembic import op
revision="0010_document_entities"
down_revision="0009_document_classification"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""CREATE TABLE document_entity_runs(
      document_id uuid PRIMARY KEY REFERENCES documents(id) ON DELETE CASCADE,
      generation integer NOT NULL DEFAULT 1,
      status varchar(20) NOT NULL CHECK(status IN ('pending','ready','failed')),
      truncated boolean NOT NULL DEFAULT false, extracted_at timestamptz
    )""")
    op.execute("""CREATE TABLE document_entities(
      id uuid PRIMARY KEY, document_id uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
      document_version integer NOT NULL, generation integer NOT NULL, section_position integer NOT NULL,
      locator varchar(300) NOT NULL, entity_type varchar(40) NOT NULL, original_text text NOT NULL,
      normalized_value text NOT NULL, start_offset integer NOT NULL, end_offset integer NOT NULL,
      extraction_method varchar(20) NOT NULL, model_identifier varchar(100) NOT NULL,
      extracted_at timestamptz NOT NULL DEFAULT now(),
      review_status varchar(20) NOT NULL DEFAULT 'unreviewed' CHECK(review_status IN ('unreviewed','confirmed','rejected')),
      reviewed_at timestamptz, reviewed_by uuid,
      CHECK(start_offset>=0 AND end_offset>start_offset),
      FOREIGN KEY(document_id,section_position) REFERENCES document_sections(document_id,position) ON DELETE CASCADE
    )""")
    op.execute("CREATE INDEX document_entities_scope ON document_entities(document_id,generation,entity_type,section_position,start_offset)")
def downgrade():
    op.execute("DROP TABLE document_entities")
    op.execute("DROP TABLE document_entity_runs")
