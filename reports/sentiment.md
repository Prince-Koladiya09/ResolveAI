# Sentiment experiment

The [source card](https://huggingface.co/datasets/niwssa/customer-chat-customized/tree/f35cc47645de506e05adbbbf5abc83430089c64d) identifies synthetic English support chats under MIT. Only the upstream training partition contributes. Preserve upstream notices if distributing any source data. No rows are published here.

The importer excluded 404 mixed examples from 1,600 chats and selected only customer turns after stripping speaker names. It ignores satisfaction scores, responses, summaries and resolution. The remaining 1,196 conversations formed just 51 lexical groups. Seed 42 assigned 832 to train, 181 to validation and 183 to the reserved test split. The labels are conversation-level annotations supplied by the dataset author. They may not reflect the customer's initial tone. No independent human validation was available.

| Classifier | Validation macro F1 |
|---|---:|
| MultinomialNB | 0.395 |
| LinearSVC | 0.350 |
| LogisticRegression | 0.343 |

Run 81415eb1-98fe-41a8-bed1-4f99cdf0dae4 took 0.92 seconds on the local CPU. The strongest candidate predicted positive for 34 of 57 negative and 36 of 61 neutral cases. Even the selected score threshold gave 59.6% error among covered examples. [Detailed metrics](sentiment-validation.json) include class support and confusion. The candidate remains inactive. The demo labels a word-based heuristic explicitly and leaves confidence null. Do not use sentiment to determine escalation.

## Reproduction

After local setup and Compose startup, run the following from the repository root. The first command downloads a pinned public parquet file when missing.

```sh
uv run --locked --group training python -m scripts.sentiment_data
uv run --locked --group training python -m resolveai.cli train --task sentiment --config configs/sentiment.yaml
```
