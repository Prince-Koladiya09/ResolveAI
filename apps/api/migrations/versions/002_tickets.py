"""Ticket concurrency, message order and replay storage."""

from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    op.execute("""
    CREATE TABLE tickets (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now(),
        subject_redacted text NOT NULL CHECK(length(subject_redacted) BETWEEN 1 AND 160),
        customer_ref text NOT NULL,
        status text NOT NULL DEFAULT 'open' CHECK(status IN ('open','in_review','resolved','escalated')),
        assignee_id uuid REFERENCES users,
        version integer NOT NULL DEFAULT 1 CHECK(version>0),
        message_revision integer NOT NULL DEFAULT 1 CHECK(message_revision>0)
    );
    CREATE INDEX ticket_queue ON tickets(status,created_at DESC,id DESC);
    CREATE INDEX ticket_recent ON tickets(created_at DESC,id DESC);
    CREATE TABLE messages (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        created_at timestamptz NOT NULL DEFAULT now(),
        ticket_id uuid NOT NULL REFERENCES tickets,
        sequence integer NOT NULL CHECK(sequence>0),
        author_kind text NOT NULL CHECK(author_kind IN ('customer','agent')),
        body_redacted text NOT NULL,
        UNIQUE(ticket_id,sequence)
    );
    CREATE TABLE request_keys (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        created_at timestamptz NOT NULL DEFAULT now(),
        actor_id uuid NOT NULL REFERENCES users,
        route text NOT NULL,
        key text NOT NULL,
        body_digest text NOT NULL,
        response_json jsonb NOT NULL,
        expires_at timestamptz NOT NULL DEFAULT now()+interval '24 hours',
        UNIQUE(actor_id,route,key)
    );
    CREATE INDEX request_expiry ON request_keys(expires_at);
    """)


def downgrade():
    op.execute("DROP TABLE request_keys, messages, tickets")
