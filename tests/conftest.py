import secrets
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from argon2 import PasswordHasher
from fastapi import Depends
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import text

from apps.api.auth import admin
from apps.api.main import create_app
from resolveai.config import Settings
from resolveai.db import connect


@pytest.fixture(scope="session")
def database():
    settings = Settings()
    root = connect(settings)
    assert settings.profile == "demo" and root.url.host in {"localhost", "127.0.0.1"}
    name = f"test_{uuid4().hex}"
    with root.connect().execution_options(isolation_level="AUTOCOMMIT") as maintenance:
        maintenance.exec_driver_sql(f"CREATE DATABASE {name}")
        try:
            url = root.url.set(database=name).render_as_string(hide_password=False)
            test = settings.model_copy(
                update={"database_url": SecretStr(url), "profile": "test"}
            )
            engine = connect(test)
            config = Config("alembic.ini")
            config.attributes["engine"] = engine
            command.upgrade(config, "head")
            engine.dispose()
            yield test
        finally:
            maintenance.exec_driver_sql(f"DROP DATABASE {name} WITH (FORCE)")
    root.dispose()


@pytest.fixture
def client(database):
    app = create_app(database)
    app.get("/admin-test", dependencies=[Depends(admin)])(lambda: True)
    with TestClient(app) as http:
        yield http


@pytest.fixture
def account(client):
    def create(role="agent"):
        email = f"{uuid4().hex}@resolveai.test"
        password = secrets.token_urlsafe()
        with client.app.state.engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO users(email,role,password_hash) VALUES(:email,:role,:hashed)"
                ),
                {
                    "email": email,
                    "role": role,
                    "hashed": PasswordHasher().hash(password),
                },
            )
        return {"email": email, "password": password}

    return create
