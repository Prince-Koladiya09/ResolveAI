# Local operations

Use `uv run --locked python -m resolveai.monitor` for an aggregate snapshot. Queue depth counts queued jobs. Lease expiries accumulate from migration 008 onward. Approval rate uses assisted decisions, edit rate uses assisted approvals, and fallback and abstention rates use all drafts. Empty denominators return null.

Drift compares the most recent 100 classified customer messages with the preceding 100. Repeated analyses of one message count once. Investigate total variation of at least 0.20 in intent mix or a change of at least 30% in mean redacted message length. These initial thresholds require operational validation. Check input sources and model versions before interpreting a shift. The report cannot retrain or promote a model. Reproduce boundary alerts with `uv run --locked pytest -q tests/test_operations.py`.

Use `docker compose logs --tail 30 api worker` on the synthetic demo. HTTP events contain a server-generated request ID, route template and status. Match worker events using the job ID returned at submission. Analysis revisions are registry run IDs. Model-backed draft events use the pinned digest when available. Errors use fixed codes. Keep all raw logs private.

## Exercises

Run only on an idle synthetic demo. Start the normal stack first. From the repository root in PowerShell, run the following with the pinned Qwen model already installed. This temporarily replaces the worker, leaves synthetic test records, and restores its configuration on exit.

```powershell
try {
  foreach ($mode in 'fixture','timeout') {
    $env:EXPECT_OUTAGE = if ($mode -eq 'timeout') {'true'} else {'false'}
    $env:EXERCISE_MODEL = if ($mode -eq 'timeout') {'qwen2.5:1.5b'} else {''}
    docker compose -f compose.yaml -f compose.exercise.yaml up -d --no-deps --wait worker
    if ($LASTEXITCODE) { throw 'Worker setup failed' }
    Push-Location apps/web
    try {
      node browser/acceptance.mjs
      if ($LASTEXITCODE) { throw 'Browser failure' }
    } finally { Pop-Location }
  }
} finally {
  $env:EXPECT_OUTAGE = $null
  $env:EXERCISE_MODEL = $null
  docker compose up -d --no-deps --wait worker
}
```

A1 runs separately in browser/review.mjs. Fixture mode exercises A2, A3 and A5 with an agent and an independent admin reviewer. The second pass exercises A4 against a closed vector endpoint and 1 ms generation timeout. The local database confirmed BM25 retrieval, timeout, and extractive fallback. CI runs the fixture cases only. Local model and latency checks require the prepared host.

The restart test exits a child worker after preparing a draft, advances lease expiry in disposable PostgreSQL, then starts a fresh process and verifies one draft. Run `uv run --locked pytest -q tests/test_review.py -k restart`. If the live queue stalls, check readiness, restart only the worker with `docker compose restart worker`, and inspect lease counts and failed jobs before retrying. See [latency results](../reports/latency.md).
