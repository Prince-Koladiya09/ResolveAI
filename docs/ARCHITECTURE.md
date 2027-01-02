# Local architecture

```mermaid
flowchart LR
  A[Reviewer browser] --> W[React console]
  W --> F[FastAPI]
  F --> P[(PostgreSQL)]
  P --> J[Leased worker]
  J --> P
  J --> M[Read-only classifiers]
  J --> R[BM25 and ONNX reranking]
  R --> Q[(Qdrant)]
  J --> O[Ollama]
```

The browser uses a same-origin proxy to the API. Sessions use signed cookies and server-side revocation. Mutations require CSRF protection and the server checks roles. Only an administrator can publish policy revisions.

A ticket write stores redacted text, an audit entry and an analysis job. The worker leases jobs, renews them while executing, and checks ownership and message revision before persisting. A restarted worker can reclaim expired work. Review requests carry an expected ticket version and an idempotency key. Decisions and status changes commit together.

The retrieval pipeline filters to the active policy revision. It combines BM25 and embedding ranks and reranks candidates when local artifacts and vector storage are available. If dense retrieval fails the worker uses lexical search. Generator timeouts can return a labelled extractive fallback. Unknown references, dangerous reply text and insufficient evidence can produce abstention. The reviewer sees evidence and must confirm approval. A retired source invalidates an old approval even while history remains readable.

The API and console bind to loopback. The local development database also binds to loopback for tests. Vector storage, worker and model server have no published ports. The worker reads local artifacts through read-only mounts. Model training, review packets and developer tooling stay outside the serving image. No customer delivery integration exists.

For local recovery see [operations](OPERATIONS.md). Retain the database backup, model manifest, prior image tags and ignored credentials together in protected storage. On a failed upgrade stop writes, restore a backup into separate storage, validate schema and evidence, then switch traffic only after operator review. Never automatically downgrade a live schema.
