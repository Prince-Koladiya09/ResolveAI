import json
from pathlib import Path

from apps.api.main import create_app

Path("openapi.json").write_bytes(
    (json.dumps(create_app().openapi(), indent=2, sort_keys=True) + "\n").encode()
)
