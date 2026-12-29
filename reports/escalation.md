# Escalation data audit

P13 inventory via `uv run --locked python -m scripts.outcomes` found zero eligible histories. The local outcome manifest was absent. No probability model was fitted.

| Excluded source | Rows at audit | Reason |
| --- | ---: | --- |
| Bitext | 26872 | Intent labels without escalation history |
| Sentiment | 1196 | Tone labels without escalation history |
| Demo database | 69 | Synthetic records and scripted actions |

PR-AUC, calibration, Brier score, review-budget recall and explanations remain unmeasured. The API returns null for escalation probability. Priority remains rule-based. See the [required historical export and validation plan](../docs/OUTCOMES.md).
