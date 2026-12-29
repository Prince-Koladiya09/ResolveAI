"""Freeze classifier decisions and isolate final evaluations."""

from alembic import op

revision = "007"
down_revision = "006"


def upgrade():
    op.execute("""
    CREATE TABLE evaluations(
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        created_at timestamptz NOT NULL DEFAULT now(),
        run_id uuid NOT NULL REFERENCES runs,
        dataset_hash text NOT NULL,
        split text NOT NULL CHECK(split IN ('validation','test')),
        release text,
        metrics jsonb NOT NULL,
        CHECK((split='test')=(release IS NOT NULL)),
        UNIQUE(release,dataset_hash)
    );
    CREATE TABLE releases(
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        created_at timestamptz NOT NULL DEFAULT now(),
        name text NOT NULL UNIQUE,
        run_id uuid NOT NULL REFERENCES runs,
        checksum text NOT NULL,
        dataset_hash text NOT NULL,
        rationale text NOT NULL,
        rollback_id uuid REFERENCES runs
    );
    CREATE TRIGGER frozen_release BEFORE UPDATE OR DELETE OR TRUNCATE ON releases
        FOR EACH STATEMENT EXECUTE FUNCTION prevent_rewrite();
    CREATE TRIGGER final_history BEFORE UPDATE OR DELETE OR TRUNCATE ON evaluations
        FOR EACH STATEMENT EXECUTE FUNCTION prevent_rewrite();
    """)


def downgrade():
    op.execute("DROP TABLE evaluations,releases")
