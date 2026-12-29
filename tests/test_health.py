import secrets

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from apps.api.main import create_app
from resolveai.config import Settings


def settings(**changes):
    values = {
        "profile": "test",
        "session_secret": secrets.token_hex(32),
        "database_url": "postgresql+psycopg://test:unused@127.0.0.1:1/test",
    }
    return Settings(_env_file=None, **(values | changes))


def test_database_outage():
    with TestClient(create_app(settings())) as client:
        assert client.get("/health/live").json() == {"status": "alive"}
        response = client.get("/health/ready")
        assert response.status_code == 503
        assert response.json() == {"status": "unavailable"}


def test_ready(monkeypatch):
    monkeypatch.setattr("apps.api.main.available", lambda engine: True)
    with TestClient(create_app(settings())) as client:
        assert client.get("/health/ready").json() == {"status": "ready"}


@pytest.mark.parametrize(
    "bad",
    [{"session_secret": ""}, {"demo_agent_password": "unused"}, {"database_url": ""}],
)
def test_production_fails_closed(bad):
    with pytest.raises(ValidationError):
        settings(profile="production", **bad)
