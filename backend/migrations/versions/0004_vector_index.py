from alembic import op
revision="0004_vector_index"
down_revision="0003_chunking"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""ALTER TABLE documents
      ADD COLUMN chunk_semantic_threshold double precision NOT NULL DEFAULT 0.55,
      ADD COLUMN index_status varchar(16) NOT NULL DEFAULT 'pending' CHECK(index_status IN ('pending','embedding','indexing','ready','failed')),
      ADD COLUMN index_generation integer NOT NULL DEFAULT 0,
      ADD COLUMN index_count integer NOT NULL DEFAULT 0,
      ADD COLUMN index_collection text,
      ADD COLUMN index_model text,
      ADD COLUMN index_revision text,
      ADD COLUMN index_error varchar(160),
      ADD COLUMN index_updated_at timestamptz NOT NULL DEFAULT now()""")
    op.execute("ALTER TABLE document_chunks ADD COLUMN model_token_count integer, ADD COLUMN vector_id uuid")
    op.execute("CREATE INDEX document_chunks_vector_id ON document_chunks(vector_id)")
    op.execute("""CREATE TABLE embedding_cache (
      organization_id uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
      content_hash char(64) NOT NULL, model_key text NOT NULL, model_token_count integer NOT NULL,
      vector jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY(organization_id,content_hash,model_key)
    )""")
    op.execute("""CREATE TABLE document_vector_collections (
      document_id uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
      collection text NOT NULL, PRIMARY KEY(document_id,collection)
    )""")
    op.execute("""CREATE TABLE vector_deletions (
      organization_id uuid NOT NULL,document_id uuid NOT NULL,collection text NOT NULL,
      created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(document_id,collection)
    )""")

def downgrade():
    for t in ("vector_deletions","document_vector_collections","embedding_cache"):op.execute(f"DROP TABLE {t}")
    op.execute("DROP INDEX document_chunks_vector_id")
    op.execute("ALTER TABLE document_chunks DROP COLUMN vector_id,DROP COLUMN model_token_count")
    for col in ("chunk_semantic_threshold","index_updated_at","index_error","index_revision","index_model","index_collection","index_count","index_generation","index_status"):
        op.execute(f"ALTER TABLE documents DROP COLUMN {col}")
