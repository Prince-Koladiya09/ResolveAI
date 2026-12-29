# Release checks

| Phase | Status | Dependency | Files | Commands | Results | Unresolved | Next |
|---|---|---|---|---|---|---|---|
| P00 | verified | none | root, src, apps, infra, tests, scripts, CI | uv sync --locked --reinstall, uv run --locked pytest -q, ruff check, npm ci, npm test -- --run, npm run build, docker compose up -d --build --wait, python -m resolveai.cli doctor | 5 Python and 1 console test passed, build and lint passed, web proxy ready, PostgreSQL healthy, .env ignored and generated secrets absent from tracked files | TestClient deprecation warning, optional services offline | Gate merge on Actions, then P01 |
