"""Lease-fenced jobs and historical analysis outputs."""

from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    op.execute("""
    CREATE TABLE jobs (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      created_at timestamptz NOT NULL DEFAULT now(),
      kind text NOT NULL CHECK(kind IN ('analyze','draft','index')),
      ticket_id uuid REFERENCES tickets,
      revision_id uuid,
      input_revision integer,
      state text NOT NULL DEFAULT 'queued' CHECK(state IN ('queued','running','succeeded','failed','superseded')),
      attempts integer NOT NULL DEFAULT 0,
      lease_token uuid,
      lease_until timestamptz,
      next_run_at timestamptz NOT NULL DEFAULT now(),
      error_code text,
      result_id uuid,
      dedupe_key text NOT NULL UNIQUE,
      CHECK((state='running')=(lease_token IS NOT NULL)),
      CHECK((state='running')=(lease_until IS NOT NULL))
    );
    CREATE INDEX runnable ON jobs(state,next_run_at);
    CREATE INDEX ticket_jobs ON jobs(ticket_id,input_revision);
    CREATE TABLE runs (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      created_at timestamptz NOT NULL DEFAULT now(),
      task text NOT NULL,
      model_name text NOT NULL,
      artifact_uri text,
      checksum text,
      dataset_hash text,
      config_json jsonb NOT NULL DEFAULT '{}',
      metrics_json jsonb NOT NULL DEFAULT '{}',
      stage text NOT NULL,
      commit_sha text NOT NULL
    );
    CREATE TABLE predictions (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      created_at timestamptz NOT NULL DEFAULT now(),
      ticket_id uuid NOT NULL REFERENCES tickets,
      input_revision integer NOT NULL,
      task text NOT NULL,
      run_id uuid NOT NULL REFERENCES runs,
      label text NOT NULL,
      confidence float CHECK(confidence BETWEEN 0 AND 1),
      reasons_json jsonb NOT NULL,
      job_id uuid NOT NULL REFERENCES jobs,
      UNIQUE(job_id, task)
    );
    CREATE INDEX prediction_lookup ON predictions(ticket_id,input_revision,task,created_at DESC);
    """)


def downgrade():
    op.execute("DROP TABLE predictions,runs,jobs")
