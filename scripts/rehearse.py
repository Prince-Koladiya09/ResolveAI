"""Exercise the committed checkout with isolated ports, images and volumes."""

import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from uuid import uuid4

import yaml


def main():
    prefix = "resolveai-check-" + uuid4().hex[:10]
    root = Path.cwd()
    (root / "artifacts").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root / "artifacts") as temp:
        work = Path(temp)
        archive = work / "source.zip"
        subprocess.run(
            ["git", "archive", "--format=zip", "-o", str(archive), "HEAD"], check=True
        )
        with zipfile.ZipFile(archive) as snapshot:
            snapshot.extractall(work)
        subprocess.run([sys.executable, "scripts/setup.py"], cwd=work, check=True)
        file = work / "compose.yaml"
        spec = yaml.safe_load(file.read_text(encoding="utf8"))
        for service in spec["services"].values():
            for i, binding in enumerate(service.get("ports", [])):
                service["ports"][i] = "127.0.0.1::" + binding.rsplit(":", 1)[1]
        spec["services"]["api"]["image"] = prefix + "-api"
        spec["services"]["worker"]["image"] = prefix + "-api"
        file.write_text(yaml.safe_dump(spec), encoding="utf8")
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(
                (
                    "COMPOSE_",
                    "POSTGRES_",
                    "DATABASE_URL",
                    "DEMO_",
                    "MODEL_",
                    "DENSE_",
                    "SESSION_SECRET",
                )
            )
        }

        def compose(*args):
            subprocess.run(
                ["docker", "compose", "-p", prefix, *args],
                cwd=work,
                env=env,
                check=True,
            )

        npm = shutil.which("npm")
        if not npm:
            raise RuntimeError("Install Node and npm before the browser rehearsal")
        subprocess.run(
            [npm, "ci", "--prefer-offline", "--no-fund", "--no-audit"],
            cwd=work / "apps/web",
            env=env,
            check=True,
        )
        try:
            compose("up", "--build", "-d", "--wait")
            endpoint = subprocess.check_output(
                ["docker", "compose", "-p", prefix, "port", "web", "5173"],
                cwd=work,
                env=env,
                text=True,
            ).strip()
            if not endpoint.startswith("127.0.0.1:"):
                raise ValueError("Expected loopback binding")
            env["DEMO_PORT"] = str(int(endpoint.split(":")[-1]))
            env["EXPECT_OUTAGE"] = "false"

            def browser(flow):
                subprocess.run(
                    ["node", str(work / "apps/web/browser" / (flow + ".mjs"))],
                    cwd=work / "apps/web",
                    env=env,
                    check=True,
                )

            browser("review")
            browser("acceptance")
            compose(
                "exec",
                "-T",
                "api",
                "python",
                "-m",
                "resolveai.cli",
                "smoke",
                "--profile",
                "demo",
            )
            # Inject failures only into this exercise's disposable worker.
            spec["services"]["worker"]["environment"].update(
                DENSE_ENABLED="true", MODEL_ID="outage-fixture"
            )
            spec["services"]["worker"]["command"] = [
                "python",
                "-c",
                (
                    "from apps.worker import main as worker\n"
                    "def offline(*args): raise ConnectionError()\n"
                    "def timeout(*args): raise TimeoutError()\n"
                    "worker.retrieve=offline\nworker.generate=timeout\nworker.main()"
                ),
            ]
            file.write_text(yaml.safe_dump(spec), encoding="utf8")
            compose("up", "--no-deps", "-d", "--wait", "worker")
            env["EXPECT_OUTAGE"] = "true"
            browser("acceptance")
            compose(
                "exec",
                "-T",
                "db",
                "sh",
                "-ec",
                "createdb -U resolveai restore_probe && pg_dump -U resolveai -Fc resolveai_demo | pg_restore --exit-on-error -U resolveai -d restore_probe",
            )
            compose(
                "exec",
                "-T",
                "db",
                "psql",
                "-U",
                "resolveai",
                "-d",
                "restore_probe",
                "-v",
                "ON_ERROR_STOP=1",
                "-c",
                "DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM reviews r JOIN tickets t ON t.id=r.ticket_id JOIN citations c ON c.draft_id=r.draft_id WHERE t.status='resolved') THEN RAISE EXCEPTION 'Missing restored evidence'; END IF; END $$;",
            )
            print("Clean demo and disposable restore verified")
        finally:
            compose("down", "--volumes")


if __name__ == "__main__":
    main()
