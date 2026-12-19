from alembic import op

revision = "0003_chunking"
down_revision = "0002_document_management"
branch_labels = None
depends_on = None

def upgrade():
    op.execute("""ALTER TABLE documents
      ADD COLUMN chunk_status varchar(16) NOT NULL DEFAULT 'pending' CHECK(chunk_status IN ('pending','chunking','ready','failed')),
      ADD COLUMN chunk_generation integer NOT NULL DEFAULT 0,
      ADD COLUMN chunk_count integer NOT NULL DEFAULT 0,
      ADD COLUMN chunk_strategy varchar(24) NOT NULL DEFAULT 'structural',
      ADD COLUMN chunk_max_tokens integer NOT NULL DEFAULT 256,
      ADD COLUMN chunk_overlap integer NOT NULL DEFAULT 32,
      ADD COLUMN chunk_error varchar(160),
      ADD COLUMN chunk_updated_at timestamptz NOT NULL DEFAULT now()""")
    op.execute("""CREATE TABLE document_chunks (
      id uuid PRIMARY KEY,
      document_id uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
      parent_id uuid REFERENCES document_chunks(id) ON DELETE CASCADE,
      kind varchar(10) NOT NULL CHECK(kind IN ('parent','child')),
      position integer NOT NULL,
      strategy varchar(24) NOT NULL,
      content text NOT NULL,
      content_hash char(64) NOT NULL,
      token_count integer NOT NULL CHECK(token_count>0),
      char_count integer NOT NULL CHECK(char_count>0),
      token_count_method varchar(40) NOT NULL,
      provenance jsonb NOT NULL,
      embedding_model text,
      embedding_revision text,
      created_at timestamptz NOT NULL DEFAULT now(),
      UNIQUE(document_id,kind,position)
    )""")
    op.execute("CREATE INDEX document_chunks_doc_kind ON document_chunks(document_id,kind,position)")

def downgrade():
    op.execute("DROP TABLE document_chunks")
    for col in ("chunk_updated_at","chunk_error","chunk_overlap","chunk_max_tokens","chunk_strategy","chunk_count","chunk_generation","chunk_status"):
        op.execute(f"ALTER TABLE documents DROP COLUMN {col}")
