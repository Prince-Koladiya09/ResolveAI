import argparse
import json
import os
import shutil
import subprocess
from uuid import UUID

import httpx

from .config import Settings
from .dataset import prepare
from .db import available, connect
from .knowledge import index
from .seed import seed_users
from .smoke import smoke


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


def index_revision(settings, revision):
    engine = connect(settings)
    try:
        with engine.begin() as conn:
            index(conn, revision)
    finally:
        engine.dispose()


def run_training(settings, args):
    from .training import train

    train(settings, args.task, args.config)


def main():
    from .inference import activate

    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(required=True)
    commands.add_parser("doctor").set_defaults(run=doctor)
    from .evaluation import evaluate, freeze

    scoring = commands.add_parser("evaluate")
    scoring.add_argument("--run", dest="run_id", type=UUID, required=True)
    scoring.add_argument("--split", choices=["validation", "test"], required=True)
    scoring.add_argument("--final", action="store_true")
    scoring.add_argument("--release")
    scoring.set_defaults(run=lambda settings: evaluate(settings, args))
    release = commands.add_parser("freeze")
    release.add_argument("--run", dest="run_id", type=UUID, required=True)
    release.add_argument("--release", required=True)
    release.add_argument("--reason", required=True)
    release.set_defaults(run=lambda settings: freeze(settings, args))
    training = commands.add_parser("train")
    training.add_argument("--task", choices=["intent", "sentiment"], required=True)
    training.add_argument("--config", required=True)
    training.set_defaults(run=lambda settings: run_training(settings, args))
    promote = commands.add_parser("activate")
    promote.add_argument("--run", dest="run_id", type=UUID, required=True)
    promote.set_defaults(run=lambda settings: activate(settings, args.run_id))
    data = commands.add_parser("prepare")
    data.add_argument("--config", required=True)
    data.set_defaults(run=lambda settings: prepare(args.config) and 0)
    check = commands.add_parser("smoke")
    check.add_argument("--profile", choices=["demo"], required=True)
    check.set_defaults(run=smoke)
    seed = commands.add_parser("seed")
    seed.add_argument("--profile", choices=["demo"], required=True)
    seed.set_defaults(run=lambda settings: seed_users(settings, args.profile))
    build = commands.add_parser("index")
    build.add_argument("--revision", type=UUID, required=True)
    build.set_defaults(run=lambda settings: index_revision(settings, args.revision))
    args = parser.parse_args()
    return args.run(Settings())


if __name__ == "__main__":
    raise SystemExit(main())
