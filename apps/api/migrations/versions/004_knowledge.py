"""Policy history and active pointers."""

from alembic import op

revision = "004"
down_revision = "003"


def upgrade():
    op.execute("""
    CREATE TABLE documents (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      created_at timestamptz NOT NULL DEFAULT now(),
      slug text UNIQUE NOT NULL,
      title text NOT NULL,
      active_revision_id uuid
    );
    CREATE TABLE revisions (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      created_at timestamptz NOT NULL DEFAULT now(),
      document_id uuid NOT NULL REFERENCES documents,
      number integer NOT NULL,
      checksum text NOT NULL,
      state text NOT NULL CHECK(state IN ('staged','indexed','active','retired','failed')),
      text_redacted text NOT NULL,
      effective_at timestamptz NOT NULL DEFAULT now(),
      retired_at timestamptz,
      index_manifest jsonb,
      UNIQUE(document_id,number),
      UNIQUE(document_id,id)
    );
    CREATE UNIQUE INDEX active_policy ON revisions(document_id) WHERE state='active';
    ALTER TABLE documents ADD FOREIGN KEY (id,active_revision_id) REFERENCES revisions(document_id,id);
    ALTER TABLE jobs ADD FOREIGN KEY(revision_id) REFERENCES revisions;
    CREATE TABLE chunks (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      created_at timestamptz NOT NULL DEFAULT now(),
      revision_id uuid NOT NULL REFERENCES revisions,
      ordinal integer NOT NULL,
      heading text NOT NULL,
      start_offset integer NOT NULL,
      end_offset integer NOT NULL,
      text text NOT NULL,
      embedding_model text,
      UNIQUE(revision_id,ordinal)
    );
    CREATE TRIGGER immutable_revision BEFORE UPDATE OF document_id,number,checksum,text_redacted ON revisions
      FOR EACH STATEMENT EXECUTE FUNCTION prevent_rewrite();
    CREATE TRIGGER immutable_chunk BEFORE UPDATE OF revision_id,ordinal,heading,start_offset,end_offset,text OR DELETE ON chunks
      FOR EACH STATEMENT EXECUTE FUNCTION prevent_rewrite();
    """)


def downgrade():
    op.execute("""
    ALTER TABLE jobs DROP CONSTRAINT jobs_revision_id_fkey;
    ALTER TABLE documents DROP CONSTRAINT documents_id_active_revision_id_fkey;
    DROP TABLE chunks,revisions,documents;
    """)
