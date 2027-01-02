# Local QLoRA decision

Retain the existing 1.5B runtime. The isolated 0.5B candidate failed the structured output requirement on all four held-out examples. The experiment used a GTX 1650 with 1,550,422,016 bytes peak allocated CUDA memory. The single-example probe loss fell from 0.47998 to 0.05680, unchanged after reload. This confirms persistence only.

| Condition | Accepted replies | Accepted abstentions | Invalid |
| --- | ---: | ---: | ---: |
| Base without evidence | 0 | 0 | 4 |
| Base with fixed passages | 0 | 0 | 4 |
| Reloaded adapter with the same passages | 0 | 0 | 4 |

Each condition included two supported and two unsupported requests. Each base condition produced three invalid JSON responses and one response with missing fields and an invalid UUID. The adapter produced four schema consistency errors. These counts came from a deterministic diagnostic replay with unchanged settings. No generated text or private identifiers were exported. The application validator stayed unchanged. Supporting evidence was supplied directly, so this measures output behavior independently of retrieval quality.

The small experiment used free decoding with a 96-token cap. The live generator has different weights and schema constraints. Evaluate constrained decoding and broader reviewed data on fresh prompts before considering another candidate. No grounding score is available.

See [run measurements](adapter.json), [replay](adapter-replay.json) and [reproduction](../training/adapter/README.md).
