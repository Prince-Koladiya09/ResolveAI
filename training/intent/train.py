import json
from pathlib import Path
from time import perf_counter

import torch
from transformers import (
    DistilBertForSequenceClassification,
    DistilBertTokenizerFast,
    set_seed,
)

from training.common import SEED, corpus, report, score
from training.intent.fetch import BASE, FILES, REVISION, verify
from training.intent.model import Intent


def main():
    set_seed(SEED)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    torch.set_num_threads(4)
    train, val, meta = corpus("intent")
    labels = meta["labels"]
    if not all(verify(BASE / name, digest) for name, digest in FILES.items()):
        raise ValueError("Base model verification failed")
    tok = DistilBertTokenizerFast.from_pretrained(BASE, local_files_only=True)
    model = DistilBertForSequenceClassification.from_pretrained(
        BASE,
        local_files_only=True,
        use_safetensors=True,
        num_labels=len(labels),
        id2label=dict(enumerate(labels)),
        label2id={k: i for i, k in enumerate(labels)},
    ).to(device)
    folder = Path("artifacts/distilbert")
    folder.mkdir(exist_ok=True)
    batch = 16
    lr = 2e-5
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, foreach=False)
    meta.update(
        device=torch.cuda.get_device_name() if device == "cuda" else device,
        batch_size=batch,
        learning_rate=lr,
        max_length=128,
        revision=REVISION,
        framework=torch.__version__,
        epochs=2,
    )

    def encode(rows, key):
        encoded = tok([r[0] for r in rows], truncation=False, verbose=False)
        meta[key] = sum(len(ids) > 128 for ids in encoded.input_ids) / len(rows)
        return [
            ids if len(ids) <= 128 else ids[:127] + [tok.sep_token_id]
            for ids in encoded.input_ids
        ]

    x = encode(train, "train_truncation")
    vx = encode(val, "validation_truncation")

    def inputs(data, index):
        return tok.pad(
            {"input_ids": [data[i] for i in index]},
            padding=True,
            return_tensors="pt",
            verbose=False,
        ).to(device)

    best = -1.0
    history = []
    start = perf_counter()
    for epoch in range(2):
        model.train()
        order = torch.randperm(len(x)).tolist()
        for offset in range(0, len(x), batch):
            index = order[offset : offset + batch]
            y = torch.tensor([train[i][1] for i in index], device=device)
            optimizer.zero_grad(set_to_none=True)
            loss = model(**inputs(x, index), labels=y).loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(
                model.parameters(), 1.0, error_if_nonfinite=True
            )
            optimizer.step()
            if offset % (batch * 100) == 0:
                print(
                    epoch + 1,
                    offset,
                    len(x),
                    round(perf_counter() - start, 1),
                    flush=True,
                )
        model.eval()
        predicted = []
        with torch.inference_mode():
            for offset in range(0, len(vx), batch):
                index = range(offset, min(offset + batch, len(vx)))
                predicted.extend(model(**inputs(vx, index)).logits.argmax(-1).tolist())
        f1 = score(val, predicted, labels)["macro_f1"]
        history.append(f1)
        if f1 > best:
            best = f1
            expected = predicted
            model.save_pretrained(folder, safe_serialization=True)
            tok.save_pretrained(folder)
    meta.update(
        seconds=perf_counter() - start,
        validation_macro_f1=history,
        peak_cuda_bytes=torch.cuda.max_memory_allocated() if device == "cuda" else None,
    )
    del model, optimizer, loss
    (folder / "metadata.json").write_text(json.dumps(meta), encoding="utf8")
    report(folder, meta, val, Intent(folder, device), expected)


if __name__ == "__main__":
    main()
