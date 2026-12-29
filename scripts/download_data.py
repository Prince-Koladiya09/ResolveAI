"""Explicit download for the fixed public corpus. No download during tests."""

from hashlib import sha256
from pathlib import Path

import httpx
import yaml

if __name__ == "__main__":
    config = yaml.safe_load(Path("configs/data.yaml").read_text())
    destination = Path(config["input"])
    if destination.exists():
        content = destination.read_bytes()
    else:
        content = (
            httpx.get(config["url"], follow_redirects=True, timeout=90)
            .raise_for_status()
            .content
        )
    if sha256(content).hexdigest() != config["sha256"]:
        raise ValueError("Dataset checksum mismatch")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not destination.exists():
        with destination.open("xb") as f:
            f.write(content)
    print("Verified", config["source"], config["revision"])
