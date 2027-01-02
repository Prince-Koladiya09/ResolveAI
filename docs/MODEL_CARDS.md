# Models and delivery limits

| Component | Selection | Scope |
| --- | --- | --- |
| Intent | TF-IDF logistic regression | Six English classes on grouped synthetic Bitext examples. Score separation controls abstention. Duplicate card investigations have a separate routing rule. [Validation](../reports/intent.md) |
| Priority | rules-v1 | Highest matching service rule wins. Corrections are human decisions. Escalation probability is unavailable. [Outcome audit](../reports/escalation.md) |
| Sentiment | heuristic-v1 | Display-only heuristic. The [linear](../reports/sentiment.md) and [BiLSTM](../reports/bilstm.md) candidates fell below the promotion threshold. |
| Retrieval | BM25, MiniLM embeddings, reciprocal rank fusion and cross-encoder | Six synthetic active policy passages. Two answerable paraphrases missed the tuned threshold. [Validation](../reports/retrieval.md) |
| Drafting | Qwen2.5 1.5B under Ollama, support-v3 | Local English drafts require human review. [Scenario measurements](../reports/generation.md) |
| Offline candidates | [DistilBERT](../reports/distilbert.md) and [QLoRA](../reports/adapter.md) | The GPU classifier has no evaluated deferral rule. The adapter failed all four held-out output checks. |

The reported intent test score measures statistical predictions before abstention. Agent-facing decisions also include explicit routing rules. No class score is presented as a calibrated probability. These data cannot establish robustness on real customer text, multilingual service, novel policies or adversarial content. No user study, independently reviewed grounding rate or measured time saving exists.

Keep the synthetic demo local. Benchmark labels and policy evidence require review, and the [blind review protocol](BLIND_REVIEW.md) explains independent scoring and adjudication. A valid citation identifies a passage but cannot establish that every generated claim is true.
