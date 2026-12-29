"""Retain lease expiry counts across successful retries."""

from alembic import op

revision = "008"
down_revision = "007"


def upgrade():
    op.execute(
        "ALTER TABLE jobs ADD COLUMN lease_expiries integer NOT NULL DEFAULT 0 CHECK(lease_expiries>=0)"
    )
