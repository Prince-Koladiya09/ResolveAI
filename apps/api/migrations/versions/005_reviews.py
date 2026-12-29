"""Human review ledger and exact evidence."""

from alembic import op

revision = "005"
down_revision = "004"


def upgrade():
    op.execute("""
    CREATE TABLE drafts (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        created_at timestamptz NOT NULL DEFAULT now(),
        ticket_id uuid NOT NULL REFERENCES tickets,
        input_revision integer NOT NULL,
        job_id uuid NOT NULL UNIQUE REFERENCES jobs,
        run_id uuid NOT NULL REFERENCES runs,
        mode text NOT NULL,
        text text,
        state text NOT NULL CHECK(state IN ('proposed','abstained','superseded','approved','rejected')),
        abstention_reason text,
        prompt_version text NOT NULL,
        retrieval_config_json jsonb NOT NULL,
        UNIQUE(ticket_id,id)
    );
    CREATE TABLE citations (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        created_at timestamptz NOT NULL DEFAULT now(),
        draft_id uuid NOT NULL REFERENCES drafts,
        chunk_id uuid NOT NULL REFERENCES chunks,
        rank integer NOT NULL,
        excerpt text NOT NULL,
        score double precision NOT NULL,
        UNIQUE(draft_id,chunk_id)
    );
    CREATE TABLE reviews (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        created_at timestamptz NOT NULL DEFAULT now(),
        ticket_id uuid NOT NULL REFERENCES tickets,
        draft_id uuid UNIQUE,
        actor_id uuid NOT NULL REFERENCES users,
        decision text NOT NULL CHECK(decision IN ('approve','edit_approve','reject','manual_approve')),
        final_text text,
        reason text,
        version_before integer NOT NULL,
        FOREIGN KEY(ticket_id,draft_id) REFERENCES drafts(ticket_id,id),
        CHECK((decision='manual_approve')=(draft_id IS NULL)),
        CHECK((decision='reject')=(final_text IS NULL)),
        CHECK(decision NOT IN ('reject','manual_approve') OR reason IS NOT NULL)
    );
    CREATE TRIGGER review_history BEFORE UPDATE OR DELETE OR TRUNCATE ON reviews
        FOR EACH STATEMENT EXECUTE FUNCTION prevent_rewrite();
    CREATE TRIGGER citation_history BEFORE UPDATE OR DELETE OR TRUNCATE ON citations
        FOR EACH STATEMENT EXECUTE FUNCTION prevent_rewrite();
    CREATE TABLE corrections (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        created_at timestamptz NOT NULL DEFAULT now(),
        ticket_id uuid NOT NULL REFERENCES tickets,
        input_revision integer NOT NULL,
        task text NOT NULL,
        original_label text NOT NULL,
        corrected_label text NOT NULL,
        reviewer_id uuid NOT NULL REFERENCES users,
        rationale text NOT NULL
    );
    CREATE FUNCTION expire_drafts() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        UPDATE drafts SET state='superseded'
        WHERE state IN ('proposed','abstained') AND id IN (
          SELECT ci.draft_id FROM citations ci JOIN chunks c ON ci.chunk_id=c.id
          WHERE c.revision_id=OLD.active_revision_id
        );
        RETURN NEW;
    END $$;
    CREATE TRIGGER expire_policy_drafts AFTER UPDATE OF active_revision_id ON documents
        FOR EACH ROW WHEN (OLD.active_revision_id IS DISTINCT FROM NEW.active_revision_id)
        EXECUTE FUNCTION expire_drafts();
    """)


def downgrade():
    op.execute("""
        DROP TRIGGER expire_policy_drafts ON documents;
        DROP FUNCTION expire_drafts();
        DROP TABLE corrections,reviews,citations,drafts;
    """)
