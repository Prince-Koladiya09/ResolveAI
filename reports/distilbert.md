# Intent model selection

On the identical 4,031 validation examples, DistilBERT improved macro F1 from 0.9967 to 0.9986. The two epochs took 405.4 seconds on a GTX 1650 with 1,287,351,296 peak allocated CUDA bytes. Epoch two won. No training or validation input exceeded 128 tokens. All 100 reload comparisons matched.

| Candidate | Macro F1 | Local p95 ms | Bundle bytes |
| --- | ---: | ---: | ---: |
| Logistic regression | 0.9967 | 0.057 | 751932 |
| DistilBERT | 0.9986 | 47.896 | 268790631 |

The linear timing covers the full validation split on CPU. The transformer timing covers 100 single-input GPU calls using the reloaded adapter. These are separate local measurements. See [neural results](distilbert-experiment.json) and [baseline](intent-validation-4f3cbe5e-0520-49d7-961b-5b2ff9628566.md).

Select logistic regression for the local release. Its measured performance is close, the deployment requires no GPU and the existing routing thresholds support abstention. The transformer lacks an evaluated rejection threshold. Its small validation gain on synthetic templates does not establish an advantage on real requests. Keep transformer weights offline.

An earlier interrupted run was discarded. The recorded run started from the pinned checkpoint and completed both epochs before the holdout was opened.
