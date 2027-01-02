# Isolated QLoRA rehearsal

The public [Qwen2.5 0.5B Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct/tree/7ae557604adf67be50417f59c2c2f167def9a775) checkpoint is used for a small CUDA experiment. The license accompanies the ignored model. It is a different checkpoint from the 1.5B Ollama service. This experiment cannot establish a quality gain for the deployed model.

From the project root in PowerShell, finish classifier training before starting this process.

```powershell
uv run --locked python -m training.adapter.fetch
uv venv --python 3.11 artifacts/adapter-env
uv pip install --python artifacts/adapter-env/Scripts/python.exe --index https://download.pytorch.org/whl/cu126 --index-strategy unsafe-first-match -r training/adapter/requirements.txt
$env:PYTHONPATH="src"
$env:PYTHONUTF8="1"
$env:HF_HUB_OFFLINE="1"
artifacts/adapter-env/Scripts/python.exe -m training.adapter.train
```

Check the base digest and available memory before loading. Use NF4 double quantization, rank 8, alpha 16, 0.05 dropout and attention query/value projections. Only target tokens contribute to the loss. First repeat one example twelve times and require lower loss and near-identical loss after reload. Discard that smoke adapter. Train the candidate from a fresh base for one epoch over eight synthetic examples.

The evaluation uses four independent synthetic requests under three conditions. Retrieval supplies fixed gold passages for two requests and no passage for the others. Validation uses the application citation and safety checks. An answer label only establishes structural acceptance. Human assessment is still required. The ungrounded control cannot appear in the product. No model or adapter is promoted by these commands.
