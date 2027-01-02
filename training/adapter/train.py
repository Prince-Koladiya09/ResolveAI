import gc
import json
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoTokenizer, set_seed

from training.adapter.checkpoint import ADAPTER, BASE, preflight
from training.adapter.evaluate import evaluate
from training.adapter.examples import TRAIN, audit
from training.adapter.fit import base, fit, probe


def main():
    set_seed(42)
    report = {
        **audit(),
        **preflight(),
        "rank": 8,
        "alpha": 16,
        "dropout": 0.05,
        "epochs": 1,
        "seed": 42,
        "lr": 2e-4,
    }
    tokenizer = AutoTokenizer.from_pretrained(BASE, local_files_only=True)
    tiny, losses = fit(base(), tokenizer, [TRAIN[0]] * 12)
    tiny.save_pretrained(ADAPTER, safe_serialization=True)
    before = probe(tiny, tokenizer)
    del tiny
    gc.collect()
    torch.cuda.empty_cache()
    restored = PeftModel.from_pretrained(base(), str(ADAPTER))
    after = probe(restored, tokenizer)
    if after >= losses[0] or abs(before - after) > 1e-3:
        raise ValueError("Overfit or reload gate failed")
    report.update(tiny_initial=losses[0], tiny_final=before, tiny_reload=after)
    print("Reload verified", after, flush=True)
    del restored
    gc.collect()
    torch.cuda.empty_cache()
    model = base()
    report["base"] = evaluate(model, tokenizer, False)
    report["retrieval"] = evaluate(model, tokenizer, True)
    trained, losses = fit(model, tokenizer, TRAIN)
    dest = ADAPTER.parent / "qlora-candidate"
    trained.save_pretrained(dest, safe_serialization=True)
    report["losses"] = losses
    del trained, model
    gc.collect()
    torch.cuda.empty_cache()
    candidate = PeftModel.from_pretrained(base(), str(dest))
    report["adapter_retrieval"] = evaluate(candidate, tokenizer, True)
    report["peak_bytes"] = torch.cuda.max_memory_allocated()
    Path("reports/adapter.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )
    print("Three conditions evaluated")


if __name__ == "__main__":
    main()
