from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from .config import Settings


def connect(settings: Settings) -> Engine:
    # Docker Desktop clock corrections can trigger premature database timers.
    timeout = 30000 if settings.profile == "demo" else 5000
    return create_engine(
        settings.database_url.get_secret_value(),
        pool_pre_ping=True,
        pool_timeout=2,
        connect_args={
            "connect_timeout": 2,
            "options": f"-c statement_timeout={timeout}",
        },
        hide_parameters=True,
    )


def available(engine: Engine) -> bool:
    try:
        with engine.connect() as connection:
            return connection.scalar(text("SELECT 1")) == 1
    except SQLAlchemyError:
        return False
