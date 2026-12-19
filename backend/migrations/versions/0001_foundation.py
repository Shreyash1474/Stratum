from alembic import op
revision = "0001_foundation"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.execute("""CREATE TABLE organizations (
        id uuid PRIMARY KEY, name varchar(120) NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("""CREATE TABLE users (
        id uuid PRIMARY KEY, email varchar(254) UNIQUE NOT NULL, password_hash text NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("""CREATE TABLE memberships (
        organization_id uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
        user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        role varchar(20) NOT NULL CHECK (role IN ('owner','member')),
        PRIMARY KEY (organization_id,user_id)
    )""")
    op.execute("""CREATE TABLE sessions (
        token_hash char(64) PRIMARY KEY, user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        organization_id uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
        expires_at timestamptz NOT NULL,
        FOREIGN KEY (organization_id,user_id) REFERENCES memberships(organization_id,user_id) ON DELETE CASCADE
    )""")
    op.execute("""CREATE TABLE documents (
        id uuid PRIMARY KEY, organization_id uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
        owner_id uuid NOT NULL REFERENCES users(id), filename varchar(255) NOT NULL,
        department varchar(40) NOT NULL, format varchar(12) NOT NULL,
        sha256 char(64) NOT NULL, size_bytes bigint NOT NULL CHECK(size_bytes > 0),
        status varchar(20) NOT NULL CHECK(status IN ('queued','processing','ready','failed')),
        error varchar(120), attempts integer NOT NULL DEFAULT 0, updated_at timestamptz NOT NULL DEFAULT now(),
        created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(organization_id,sha256)
    )""")
    op.execute("""CREATE TABLE document_sections (
        document_id uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
        position integer NOT NULL, locator varchar(300) NOT NULL, content text NOT NULL,
        PRIMARY KEY(document_id,position)
    )""")
    op.execute("CREATE INDEX documents_org_created ON documents(organization_id,created_at DESC)")

def downgrade():
    for table in ('document_sections','documents','sessions','memberships','users','organizations'):
        op.execute(f"DROP TABLE {table}")
