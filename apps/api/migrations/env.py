from alembic import context

from resolveai.config import Settings
from resolveai.db import connect

engine = context.config.attributes.get("engine") or connect(Settings())
with engine.connect() as connection:
    context.configure(connection=connection, transactional_ddl=True)
    with context.begin_transaction():
        context.run_migrations()
