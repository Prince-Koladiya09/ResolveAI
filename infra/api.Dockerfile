FROM python:3.11-slim
COPY --from=ghcr.io/astral-sh/uv:0.9.17 /uv /usr/local/bin/uv
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --group dense --no-install-project
COPY src src
COPY data/fixtures/tickets.json data/fixtures/tickets.json
COPY apps/api apps/api
COPY apps/worker apps/worker
COPY alembic.ini .
RUN uv sync --locked --no-dev --group dense && useradd --create-home desk
ENV PATH="/srv/.venv/bin:${PATH}" PYTHONDONTWRITEBYTECODE=1
USER desk
CMD ["uvicorn","apps.api.main:create_app","--factory","--host","0.0.0.0","--no-access-log"]
