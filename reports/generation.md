# Local generation checks

The [Qwen2.5 1.5B Ollama release](https://ollama.com/library/qwen2.5:1.5b) lists Apache 2.0. This demo uses the smaller checkpoint because Docker shares about 7.6 GiB of memory across services. No cloud inference endpoint is configured.

The support-v3 prompt uses a 3,072-token context, temperature 0.1, seed 42 and a 250-token output limit. The checked manifest is 65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b. Decisions record the prompt revision, generation mode, model digest when available, retrieval configuration, exact excerpts and actor.

## Adapter checks

The disposable PostgreSQL run used the real local Ollama adapter with lexical evidence. The model call times below are single observations, including schema processing. They do not estimate a latency percentile.

| Scenario | Result |
|---|---|
| A1 | Generated billing draft in 9.17 s. Edited review persisted as resolved. |
| A2 | No eligible passage. Abstained before inference and escalated. |
| A3 | First draft took 8.41 s. Replacing the return policy caused a 409 on approval. Regeneration took 7.45 s and cited revision 2. |
| A4 | With an unreachable dense service and an injected 1 ms generation timeout, three attempts took 0.77 s. Lexical excerpts remained accessible and a manual decision persisted. |

During development, one smoke session returned 401, and an initial output combined a citation with an abstention. A later replacement-policy reply failed validation. Invalid outputs were withheld. The revised schema separates abstention from answers. The prompt masks customer numbers so policy periods must come from the supplied passage. This also hides potentially useful quantities. An agent should check the conversation and evidence before approving. Citation membership and numeric checks cannot establish factual support. No blind human ratings are available.

Run `docker compose exec -T worker python -m evaluation.generation` after starting the inference profile. It creates a temporary database owned by the local demo role and removes it after the run. The worker image currently emits a Starlette test-client deprecation warning for this diagnostic.
