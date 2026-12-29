# ResolveAI

Local English-language support desk for a fictional shop. See [release checks](docs/PROGRESS.md) for implemented functionality.

## Local demo

From the repository root, with Docker Compose v2 and Python installed, use these commands in PowerShell or a POSIX shell.

```sh
python scripts/setup.py
docker compose up --build -d --wait
docker compose exec api python -m resolveai.cli doctor
```

Run setup once. It creates a private .env and refuses to overwrite one. Keep this file with your local volume. Open http://127.0.0.1:5173 and check the connection. The API listens on host port 8100 and PostgreSQL on 55432. All published ports bind to loopback. The development server proxies requests to the API. Optional model services can be unavailable during bootstrap.

Use `docker compose down` to stop services while retaining the database.

## Development

Install uv 0.9.17 and Node 22.12+ or 24. With the demo running, use:

```sh
uv sync --locked --python 3.11
uv run --locked ruff check
uv run --locked pytest -q
uv run --locked python -m resolveai.cli doctor
cd apps/web
npm ci
npm test -- --run
npm run build
```

For host development stop the web and API containers with `docker compose stop web api` from the root. Start `uv run uvicorn apps.api.main:create_app --factory --port 8100` there and run `npm run dev` in apps/web in a second terminal.
