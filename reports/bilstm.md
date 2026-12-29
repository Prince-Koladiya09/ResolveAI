# Sentiment experiment

The masked BiLSTM scored 0.3144 validation macro F1 on 181 examples. Keep the existing baseline. Positive recall increased but neutral recall fell to 0.115. Inspect class ambiguity and template groups with human annotators before another run. Neither model justifies autonomous decisions.

| Variant | Negative recall | Neutral recall | Positive recall | p95 ms | Bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| TF-IDF | 0.281 | 0.328 | 0.587 | 0.105 | 128377 |
| BiLSTM | 0.228 | 0.115 | 0.714 | 7.609 | 711586 |

CPU training took 13.05 s for seven epochs on 832 training examples. Best loss was at epoch four. Peak working set was 419692544 bytes. The initial implicit mask failed the padding test. Explicit masks passed and the reloaded adapter matched 100 validation labels. Graph execution reduced the observed eager p95 of 903 ms. Neural latency covers the first 100 validation rows and linear latency covers all 181. Neural size includes checkpoint and metadata. These are local estimates.

See [experiment](bilstm-experiment.json) and [baseline](sentiment-validation-81415eb1-98fe-41a8-bed1-4f99cdf0dae4.md).
