# Docker latency

Run `uv run --locked python -m scripts.load` against the local synthetic demo. Ten concurrent HTTP clients share an authenticated agent session and one newly created ticket. Each operation has 20 warm-ups followed by 200 measured requests with no retries. Nearest-rank p95 includes error responses. Each POST uses a fresh idempotency key. Worker inference runs asynchronously outside the measured request.

| Run | Read p95 ms | Read failures | Submit p95 ms | Submit failures |
| --- | ---: | ---: | ---: | ---: |
| Initial | 350.01 | 8 | 163.64 | 0 |
| Shared read locks | 297.29 | 0 | 329.14 | 6 |
| Shared locks and 30 s demo statement timeout | 314.56 | 0 | 160.68 | 0 |

All measured failures returned HTTP 503. The first run's read warm-up output was truncated. The second run also had two failed submission warm-ups. Both final warm-ups had zero failures. The final run met the 500 ms target. These are local observations, with no claim about production throughput.

PostgreSQL reported 18 statement timeouts during the first two runs. Some API failures took under 200 ms against a 5 s statement timeout. Sampling wall time minus monotonic time inside Docker showed an 11.78 s range over 500 samples spaced about 10 ms apart. This suggests clock jumps. Causality is unresolved. The demo allows longer statements and may now wait longer on genuine database stalls. Other profiles retain 5 s. No expiry or policy eligibility check was relaxed.
