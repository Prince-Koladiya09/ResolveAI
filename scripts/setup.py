"""Generate a private local environment once, without displaying credentials."""

import secrets
from pathlib import Path

template = Path(".env.example").read_text()
password = secrets.token_hex(24)
template = template.replace("REPLACE_ME", password).replace(
    "POSTGRES_PASSWORD=", f"POSTGRES_PASSWORD={password}"
)
for key in ("SESSION_SECRET", "DEMO_AGENT_PASSWORD", "DEMO_ADMIN_PASSWORD"):
    template = template.replace(f"{key}=", f"{key}={secrets.token_hex(32)}")
with Path(".env").open("x", encoding="utf-8") as env:
    env.write(template)
