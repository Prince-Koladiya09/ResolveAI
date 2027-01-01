# Escalation outcome requirements

Run `uv run --locked python -m scripts.outcomes` for aggregate inventory. The command reads local prepared corpus manifests, counts demo tickets and checks the optional ignored file `artifacts/outcomes.jsonl`. It never trains a classifier. Keep customer data out of the repository. Any future history requires authorized collection, a documented retention basis and a deletion process.

A historical export contains one de-identified JSON object per ticket. Use a stable opaque 64-character lowercase hexadecimal key. Include source (historical or synthetic), created and observed_until as offset-aware timestamps, a boolean complete indicating continuous event capture and an escalations array with at and actor (human or automation). Empty arrays require explicit evidence of complete follow-up. Do not include text or customer identifiers. Invalid records are counted without logging values.

A positive requires at least one human escalation from creation through exactly 24 hours. A complete negative has none in that interval. Exclude incomplete windows even if an early event exists. Reject inconsistent timelines and repeated keys. Source provenance needs separate verification. Both outcomes are necessary for review and insufficient by themselves for training.

Before fitting any model, approve data quality and class support for a chronological train, calibration and holdout split. Keep related conversations together and purge windows crossing a split boundary. Build a separate feature table using only timestamped creation-time data. Derive prior complaint counts strictly before creation. Do not feed label records, future messages, status, resolution times or reviewer actions to classifiers.

Compare logistic regression and XGBoost using PR-AUC, Brier score, calibration curves and recall at a declared 10% review budget. Examine SHAP attributions where supported. Document validation and rollback before considering a calibrated model. Priority rules remain independent and humans control escalation.
