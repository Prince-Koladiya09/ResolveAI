import argparse
import json
import os
import shutil
import subprocess

import httpx

from .config import Settings
from .db import available, connect


def reachable(url):
    try:
        return httpx.get(url, timeout=2, trust_env=False).is_success
    except httpx.HTTPError:
        return False


def gpu_available():
    try:
        return bool(
            shutil.which("nvidia-smi")
            and subprocess.check_output(
                ["nvidia-smi", "-L"], timeout=3, stderr=subprocess.DEVNULL
            ).startswith(b"GPU")
        )
    except (OSError, subprocess.SubprocessError):
        return False


def doctor(settings):
    engine = connect(settings)
    try:
        ready = available(engine)
    finally:
        engine.dispose()
    print(
        json.dumps(
            {
                "profile": settings.profile,
                "postgres": ready,
                "qdrant": reachable(settings.qdrant_url + "/readyz"),
                "ollama": reachable(settings.ollama_url + "/api/tags"),
                "model_configured": bool(settings.model_id),
                "artifact_files": sum(
                    p.is_file() for p in settings.artifact_dir.rglob("*")
                ),
                "cpu_count": os.cpu_count(),
                "nvidia_gpu": gpu_available(),
            },
            indent=2,
        )
    )
    return 0 if ready else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_subparsers(required=True).add_parser("doctor").set_defaults(run=doctor)
    args = parser.parse_args()
    return args.run(Settings())


if __name__ == "__main__":
    raise SystemExit(main())
