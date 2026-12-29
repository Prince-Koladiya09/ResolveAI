# Local retrieval validation

The pinned quantized MiniLM encoder and MS MARCO cross-encoder ran on CPU with two ONNX threads in Docker. The [raw summary](retrieval-validation.json) records source model revisions and artifact checksums, corpus fingerprint, per-query top result and metrics. Each of the six active policies has one chunk. The 18 answerable validation questions each require a single passage, identified by document slug and exact span. Six unsupported questions test rejection. No benchmark query is indexed.

| Method | Recall@5 | MRR@10 | p95 milliseconds |
|---|---:|---:|---:|
| BM25 | 0.833 | 0.806 | 2.51 |
| Dense | 1.000 | 0.963 | 7.02 |
| Reciprocal rank fusion | 1.000 | 1.000 | 8.68 |
| Fusion and reranking | 1.000 | 1.000 | 64.39 |

These are single-pass validation timings across 24 queries after indexing, excluding model initialization and HTTP request handling. A five-result cutoff on a six-passage corpus is permissive. No independent test result or generalization claim follows from these numbers. Reranking added latency without improving ranking on this set. Its score enabled a rejection threshold. Scores are uncalibrated.

Selecting a threshold just above the strongest unsupported query and rounding up to -10.18 rejected all six unsupported cases but also rejected two valid paraphrases about payments and unauthorized access. Accepted correct answers covered 16/18. These are tuning-set observations. Review low-coverage cases with a person. A missing dense service falls back to lexical retrieval.

The benchmark checks repeat upserts by point count and verifies that a removed ID cannot be returned even when its vector is still present. A separate PostgreSQL integration test covers atomic retirement and access to historical evidence. The worker synchronizes live vectors on demand when the active set changes. Stale vectors remain in storage until maintenance and are excluded by active ID filters before ranking and a database check afterward.
