# Offline classifier comparisons

Run from the repository root after preparing the same redacted splits as the linear models. Use separate Python 3.11 environments and finish one experiment before starting the next. The following commands target Windows and CUDA 12.6 for the transformer. Keep all weights and environments in ignored storage.

```powershell
$env:PYTHONPATH = "src"
$env:PYTHONUTF8 = "1"
uv venv --python 3.11 artifacts/tf-env
uv pip install --python artifacts/tf-env/Scripts/python.exe -r training/sentiment/requirements.txt
$env:TF_NUM_INTRAOP_THREADS = "4"
$env:TF_NUM_INTEROP_THREADS = "2"
artifacts/tf-env/Scripts/python.exe -m training.sentiment.check
artifacts/tf-env/Scripts/python.exe -m training.sentiment.train
```

The independent synthetic test compares predictions on padding of different lengths and a saved checkpoint. Training adapts the vocabulary only on the training split. UTF-8 mode is required for the saved vocabulary.

```powershell
uv run --locked python -m training.intent.fetch
uv venv --python 3.11 artifacts/torch-env
uv pip install --python artifacts/torch-env/Scripts/python.exe --index https://download.pytorch.org/whl/cu126 --index-strategy unsafe-first-match -r training/intent/requirements.txt
$env:HF_HUB_OFFLINE = "1"
artifacts/torch-env/Scripts/python.exe -m training.intent.train
```

The download verifies the [base model](https://huggingface.co/distilbert/distilbert-base-uncased/tree/12040accade4e8a0f71eabdb258fecc2e7e948be) and tokenizer against pinned identifiers. Training uses AdamW, dynamic padding and validation macro F1 selection. Reports include timings and memory. Model adapters expose rank and predict for offline comparison. The first 100 validation labels must match after reload. Scores are uncalibrated. Neither adapter is registered for serving or bundled in the worker.
