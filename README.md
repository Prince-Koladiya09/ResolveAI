# ResolveAI

Local English-language support desk for a fictional shop. See [release checks](docs/PROGRESS.md) for implemented functionality.

## Local release

ResolveAI classifies requests, retrieves policy passages and proposes replies for a human reviewer. Approval records a local decision without contacting customers.

![A reviewer compares a synthetic duplicate payment request with the active card policy](docs/demo/evidence.png)

Follow the [three-minute walkthrough](docs/DEMO.md), inspect the [architecture](docs/ARCHITECTURE.md) or review the [model cards](docs/MODEL_CARDS.md).

| Measurement | Local result |
| --- | --- |
| [Frozen intent test](reports/intent-test-4f3cbe5e-0520-49d7-961b-5b2ff9628566.md) | 0.9967 macro F1 before abstention on 4,031 synthetic examples. Routed coverage 95.16% |
| [Retrieval validation](reports/retrieval.md) | Hybrid Recall@5 of 1.00 on 18 answerable cases across six active passages. Two missed the answer threshold |
| [HTTP load](reports/latency.md) | Final p95 of 315 ms for ticket reads and 161 ms for job submissions with ten clients. Earlier runs had intermittent 503s |

The [release manifest](reports/release.json) records model identities and evidence checksums. The [80-case candidate packet](reports/review-packet.json) still requires [human review](docs/BLIND_REVIEW.md). Human support ratings and time savings remain unmeasured. [Escalation outcomes](reports/escalation.md) are unavailable. A local PostgreSQL clock shift coincided with intermittent missing policy results in tests. The exact cause is unresolved.

For recovery and reproduction see [operations](docs/OPERATIONS.md), [fresh installation and restore](docs/ROLLBACK.md) and [offline experiments](training/README.md). AWS deployment is deferred.

## Local demo

From the repository root, with Docker Compose v2 and Python installed, use these commands in PowerShell or a POSIX shell.

```sh
python scripts/setup.py
docker compose up --build -d --wait
docker compose exec api python -m resolveai.cli doctor
```

Run setup once. It creates a private .env and refuses to overwrite one. Keep this file with your local volume. Open http://127.0.0.1:5173 and check the connection. The API listens on host port 8100 and PostgreSQL on 55432. All published ports bind to loopback. The development server proxies requests to the API. Optional model services can be unavailable during bootstrap.

Use `docker compose down` to stop services while retaining the database.

## Review a demo ticket

Sign in as the agent, create a ticket with “My card was charged twice. Both charges are posted.” and claim it. Request a draft, open the source and compare the excerpt with the active revision. Rewrite it for the customer, check the confirmation box and approve locally. ResolveAI stores the decision without sending a message. A manual approval requires a reason.

The extractive workflow uses policy text verbatim. It can include internal guidance, so check suitability before approval. Trained intent predictions require a promoted artifact. Administrators can upload, inspect, activate and retire revisions under Knowledge. Use the same title and slug when replacing a policy.

Run `docker compose exec api python -m resolveai.cli smoke --profile demo` to create and resolve one synthetic billing ticket with an audit trail. Browser checks from apps/web are `node browser/session.mjs`, `node browser/ticket.mjs`, `node browser/knowledge.mjs`, `node browser/review.mjs` and `node browser/evaluation.mjs`. They leave synthetic records in the demo database.

## Development

Sign in with agent@resolveai.test or admin@resolveai.test using the corresponding DEMO_AGENT_PASSWORD or DEMO_ADMIN_PASSWORD from your local .env. Seeding preserves existing passwords. Only use this Compose configuration for local demo data.

From the root use `uv run alembic upgrade head` and `uv run python -m resolveai.cli seed --profile demo` for manual setup against the running database. Compose runs both at API startup. Tests require this local database service and create a disposable database with an independent schema.

After changing routes run `uv run python -m scripts.schema` then `npm run generate --prefix apps/web`. To test session persistence from apps/web use `npx playwright install chromium --only-shell` then `node browser/session.mjs`.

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

## Training data

Read [the corpus audit](reports/bitext.md) and [annotation guide](docs/ANNOTATION.md). From the root after setup, fetch the pinned public dataset explicitly and prepare the local split.

```sh
uv run python -m scripts.download_data
uv run python -m resolveai.cli prepare --config configs/data.yaml
```

The importer aborts on unexpected checksums or malformed records. Keep data/raw and artifacts local. The demo service and CI require neither a download nor training.

## Optional dense profile

Use `uv run python -m resolveai.networks` from the root for the two explicit model downloads. Set DENSE_ENABLED=true and COMPOSE_PROFILES=dense in the private .env file, then run `docker compose --profile dense up -d --build --wait`. The profile keeps Qdrant on the Compose network. Use `docker compose exec worker python -m evaluation.retrieval` for the disposable benchmark with the original six demo policies. See [retrieval results](reports/retrieval.md). Remove COMPOSE_PROFILES and set DENSE_ENABLED=false for lexical-only operation.

## Local generation

For the optional inference profile, run `docker compose --profile inference up -d ollama`, then explicitly download the model with `docker compose exec ollama ollama pull qwen2.5:1.5b`. Set MODEL_ID=qwen2.5:1.5b and COMPOSE_PROFILES=dense,inference in .env if the dense profile is configured. For lexical-only retrieval use COMPOSE_PROFILES=inference. Recreate the worker with `docker compose up -d --build --wait`.

Run `docker compose exec -T worker python -m evaluation.generation` to exercise real generation and injected outages. See [model checks and limitations](reports/generation.md). Clear MODEL_ID and remove inference from COMPOSE_PROFILES to return to extractive mode. A digest mismatch prevents use of the model. Keep the pinned digest unless you have independently reviewed and tested a new checkpoint.

## Intent model

With Compose running, train locally using `uv run --locked --group training python -m resolveai.cli train --task intent --config configs/intent.yaml`. Inspect reports/intent-validation.json and compare against [the baseline](reports/intent.md). The CLI registers a candidate. After review, use `uv run python -m resolveai.cli activate --run RUN_UUID` with the printed identifier. The worker reads checksummed JSON from artifacts/models via a read-only bind mount. Activation requeues open synthetic cases. Keep artifacts with the database across restarts.

### Evaluation

Use `uv run --locked python -m resolveai.cli evaluate --run <uuid> --split validation` with locally prepared splits and artifacts. Compare runs in the admin console on the same task and dataset. Import aggregate reports into ignored local MLflow storage with `uv run --locked --group tracking python -m scripts.track`.

After selection, use `uv run --locked python -m resolveai.cli freeze --run <uuid> --release v1 --reason "<selection rationale>"`. The one-time holdout command is `uv run --locked python -m resolveai.cli evaluate --run <uuid> --split test --release v1 --final`. Reserve it for final evaluation. Human generation ratings remain pending under [the blind review protocol](docs/BLIND_REVIEW.md).
