from argon2 import PasswordHasher
from sqlalchemy import text
from sqlalchemy.engine import make_url

from .db import connect


def seed_users(settings, profile):
    url = make_url(settings.database_url.get_secret_value())
    if (
        settings.profile != "demo"
        or profile != "demo"
        or url.database != "resolveai_demo"
        or url.host not in ("localhost", "127.0.0.1", "db", "::1")
    ):
        raise ValueError("Demo seeding requires the local demo database")
    hasher = PasswordHasher()
    engine = connect(settings)
    try:
        with engine.begin() as conn:
            for role, password in (
                ("agent", settings.demo_agent_password),
                ("admin", settings.demo_admin_password),
            ):
                if not password or len(password.get_secret_value()) < 12:
                    raise ValueError(
                        "Demo passwords must contain at least 12 characters"
                    )
                conn.execute(
                    text("""
                    INSERT INTO users(email,password_hash,role) VALUES(:email,:hashed,:role)
                    ON CONFLICT(email) DO NOTHING
                """),
                    {
                        "email": f"{role}@resolveai.test",
                        "hashed": hasher.hash(password.get_secret_value()),
                        "role": role,
                    },
                )
    finally:
        engine.dispose()
