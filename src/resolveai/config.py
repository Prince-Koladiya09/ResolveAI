from pathlib import Path
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", hide_input_in_errors=True
    )
    profile: Literal["demo", "test", "production"]
    database_url: SecretStr
    session_secret: SecretStr
    demo_agent_password: SecretStr | None = None
    demo_admin_password: SecretStr | None = None
    qdrant_url: str = "http://127.0.0.1:6333"
    dense_enabled: bool = False
    rerank_minimum: float = -10.18
    ollama_url: str = "http://127.0.0.1:11434"
    model_id: str = ""
    model_digest: str = (
        "65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b"
    )
    generation_timeout: float = 45.0
    artifact_dir: Path = Path("artifacts")

    @model_validator(mode="after")
    def validate_secrets(self):
        from sqlalchemy.engine import make_url
        from sqlalchemy.exc import ArgumentError

        try:
            url = make_url(self.database_url.get_secret_value())
        except (ArgumentError, ValueError):
            raise ValueError("invalid database URL") from None
        if (
            url.drivername != "postgresql+psycopg"
            or not url.password
            or url.password == "REPLACE_ME"
        ):
            raise ValueError("configure a PostgreSQL connection with credentials")
        if len(self.session_secret.get_secret_value().strip()) < 32:
            raise ValueError("session secret must contain at least 32 characters")
        if self.profile == "production" and (
            self.demo_agent_password or self.demo_admin_password
        ):
            raise ValueError("remove demo credentials in production")
        return self
