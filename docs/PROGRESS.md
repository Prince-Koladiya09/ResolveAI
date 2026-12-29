# Release checks

| Phase | Status | Dependency | Files | Commands | Results | Unresolved | Next |
|---|---|---|---|---|---|---|---|
| P00 | verified | none | root, src, apps, infra, tests, scripts, CI | uv sync --locked --reinstall, uv run --locked pytest -q, ruff check, npm ci, npm test -- --run, npm run build, docker compose up -d --build --wait, python -m resolveai.cli doctor | 5 Python and 1 console test passed, build and lint passed, web proxy ready, PostgreSQL healthy, .env ignored and generated secrets absent from tracked files | TestClient deprecation warning, optional services offline | Gate merge on Actions, then P01 |
| P01 | verified | P00 Actions 52460924455 | migrations, auth, seed, OpenAPI, console, CI | uv run alembic upgrade head, seed --profile demo twice, uv run --locked pytest -q, npm test -- --run, npm run build, docker compose up -d --build --wait, node browser/session.mjs | One account per role, 8 Python and 2 web tests passed, Chromium verified both roles across reload and logout. TestClient warning resolved | Optional model services offline | Gate merge on Actions, then P02 |
