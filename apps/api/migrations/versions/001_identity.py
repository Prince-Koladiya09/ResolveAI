"""Identity and immutable audit log."""

from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.execute("""
    CREATE TABLE users (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        created_at timestamptz NOT NULL DEFAULT now(),
        email text NOT NULL UNIQUE CHECK (email = lower(trim(email))),
        password_hash text NOT NULL,
        role text NOT NULL CHECK (role IN ('agent','admin')),
        active boolean NOT NULL DEFAULT true
    );
    CREATE TABLE sessions (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        created_at timestamptz NOT NULL DEFAULT now(),
        user_id uuid NOT NULL REFERENCES users,
        token_digest text UNIQUE NOT NULL,
        csrf_digest text NOT NULL,
        expires_at timestamptz NOT NULL,
        revoked_at timestamptz
    );
    CREATE INDEX sessions_user ON sessions(user_id);
    CREATE TABLE login_limits (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        created_at timestamptz NOT NULL DEFAULT now(),
        bucket text UNIQUE NOT NULL,
        attempts integer NOT NULL DEFAULT 1
    );
    CREATE TABLE audit_events (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        created_at timestamptz NOT NULL DEFAULT now(),
        actor_id uuid REFERENCES users,
        action text NOT NULL,
        entity_kind text NOT NULL,
        entity_id uuid NOT NULL,
        request_id text NOT NULL,
        metadata_redacted jsonb NOT NULL DEFAULT '{}'
    );
    CREATE FUNCTION prevent_rewrite() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        RAISE EXCEPTION 'History is immutable';
    END $$;
    CREATE TRIGGER audit_history BEFORE UPDATE OR DELETE OR TRUNCATE ON audit_events
        FOR EACH STATEMENT EXECUTE FUNCTION prevent_rewrite();
    """)


def downgrade():
    op.execute(
        "DROP TABLE audit_events, login_limits, sessions, users; DROP FUNCTION prevent_rewrite()"
    )
