"""Register deterministic demo components and refresh open cases."""

from alembic import op

revision = "006"
down_revision = "005"


def upgrade():
    op.execute("""
        INSERT INTO runs(task,model_name,stage,commit_sha,config_json)
        VALUES('priority','rules-v1','rules','d858351','{"policy":"takeover-first"}'),
              ('sentiment','heuristic-v1','heuristic','unavailable',jsonb_build_object('calibrated',false)),
              ('intent','unavailable','disabled','unavailable','{}');
        INSERT INTO jobs(kind,ticket_id,input_revision,dedupe_key)
            SELECT 'analyze',id,message_revision,concat('triage-v1-',id) FROM tickets
            WHERE status='open' AND customer_ref LIKE 'demo-%';
    """)


def downgrade():
    # Run rows may still be referenced by immutable historical analysis.
    pass
