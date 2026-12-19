from alembic import op

revision = "0002_document_management"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None

def upgrade():
    op.execute("ALTER TABLE documents DROP CONSTRAINT documents_organization_id_sha256_key")
    op.execute("ALTER TABLE documents ADD CONSTRAINT documents_owner_sha_unique UNIQUE(organization_id,owner_id,sha256)")
    op.execute("ALTER TABLE documents ADD COLUMN family_id uuid")
    op.execute("UPDATE documents SET family_id=id")
    op.execute("ALTER TABLE documents ALTER COLUMN family_id SET NOT NULL")
    op.execute("ALTER TABLE documents ADD COLUMN version integer NOT NULL DEFAULT 1 CHECK(version>0)")
    op.execute("ALTER TABLE documents ADD COLUMN visibility varchar(20) NOT NULL DEFAULT 'organization' CHECK(visibility IN ('organization','private'))")
    op.execute("ALTER TABLE documents ADD COLUMN storage_driver varchar(10) NOT NULL DEFAULT 'local' CHECK(storage_driver IN ('local','s3'))")
    op.execute("ALTER TABLE documents ADD CONSTRAINT document_family_version_unique UNIQUE(organization_id,family_id,version)")
    op.execute("""CREATE TABLE document_families (
        id uuid PRIMARY KEY, organization_id uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
        owner_id uuid NOT NULL REFERENCES users(id), next_version integer NOT NULL CHECK(next_version>1)
    )""")
    op.execute("INSERT INTO document_families(id,organization_id,owner_id,next_version) SELECT id,organization_id,owner_id,2 FROM documents")
    op.execute("""CREATE TABLE document_access_rules (
        document_id uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
        user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        PRIMARY KEY(document_id,user_id)
    )""")
    op.execute("""CREATE TABLE organization_invitations (
        token_hash char(64) PRIMARY KEY,
        organization_id uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
        email varchar(254) NOT NULL, expires_at timestamptz NOT NULL,
        used_at timestamptz
    )""")
    op.execute("""CREATE TABLE audit_events (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        organization_id uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
        actor_id uuid REFERENCES users(id) ON DELETE SET NULL,
        action varchar(60) NOT NULL, document_id uuid,
        created_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("CREATE INDEX audit_organization_time ON audit_events(organization_id,created_at DESC,id DESC)")

def downgrade():
    for table in ("audit_events","organization_invitations","document_access_rules","document_families"):
        op.execute(f"DROP TABLE {table}")
    op.execute("ALTER TABLE documents DROP CONSTRAINT document_family_version_unique")
    op.execute("ALTER TABLE documents DROP CONSTRAINT documents_owner_sha_unique")
    op.execute("ALTER TABLE documents ADD CONSTRAINT documents_organization_id_sha256_key UNIQUE(organization_id,sha256)")
    for col in ("storage_driver","visibility","version","family_id"):
        op.execute(f"ALTER TABLE documents DROP COLUMN {col}")
