"""Replay the same controls and expose error types without storing generated text."""

import json
from pathlib import Path

from peft import PeftModel
from transformers import AutoTokenizer, set_seed

from training.adapter.checkpoint import ADAPTER, BASE, preflight
from training.adapter.evaluate import evaluate
from training.adapter.fit import base


def main():
    preflight()
    set_seed(42)
    tokenizer = AutoTokenizer.from_pretrained(BASE, local_files_only=True)
    model = base()
    rows = {
        "base": evaluate(model, tokenizer, False),
        "retrieval": evaluate(model, tokenizer, True),
    }
    candidate = PeftModel.from_pretrained(
        model, str(ADAPTER.parent / "qlora-candidate")
    )
    rows["adapter_retrieval"] = evaluate(candidate, tokenizer, True)
    Path("reports/adapter-replay.json").write_text(
        json.dumps(rows, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
