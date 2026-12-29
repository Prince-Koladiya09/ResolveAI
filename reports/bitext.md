# Intent corpus audit

The [English Bitext support dataset](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset/tree/430d1a89bd93bd1fa23c16f29dd53e73f0087443) is externally labeled synthetic data. Its dataset card lists CDLA-Sharing-1.0. The repository distributes aggregate counts, source metadata and mapping instructions only. Keep raw and transformed rows local. No real customer history was supplied.

Source fields used are instruction and intent. Ignore responses and flags. Map 27 labels to six using configs/data.yaml. The technical class covers registration problems only. Billing examples emphasize invoices and payment issues. Cancellation and order changes fall under other. This limits generalization to duplicate charges, checkout errors and takeover cases.

| Label | Train | Validation | Test |
|---|---:|---:|---:|
| account | 3491 | 748 | 748 |
| billing | 3463 | 742 | 742 |
| delivery | 3471 | 744 | 744 |
| other | 5592 | 1198 | 1198 |
| refund | 2094 | 449 | 449 |
| technical | 699 | 150 | 150 |
| All | 18810 | 4031 | 4031 |

Across 26,872 records, 0 labels were missing or rejected. Length ranged from 1 to 16 words with a median of 8. Seed 42 produced 22,139 groups, including 2,197 groups with multiple members. Normalize slots and polite prefixes, join supplied conversation and template IDs if present and merge character four-gram sets with Jaccard similarity at least 0.85. Bitext supplies neither conversation nor template IDs. Lexical grouping can miss semantic paraphrases. Validation found no shared group IDs across splits. The test split remains reserved.

The local manifest includes row hashes, source revision and split assignments. Two preparation runs produced byte-identical manifests. Dataset SHA-256 is cd7aed59f370c9434c74016f14166d92041b7b165f729ebbe61f96673b93f429. The 31 fictional demo cases including five unsupported questions are stored separately and excluded from these counts.
