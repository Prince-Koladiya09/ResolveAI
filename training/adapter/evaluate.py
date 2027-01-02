from uuid import UUID

import torch
from pydantic import ValidationError

from resolveai.output import validate
from training.adapter.examples import HELD, example


def prompt(tokenizer, row, grounded=True):
    messages, target, sources = example(row, grounded)
    ids = tokenizer.apply_chat_template(
        messages, tokenize=True, add_generation_prompt=True
    )
    return ids, target, [{**s, "id": UUID(s["id"])} for s in sources]


@torch.inference_mode()
def evaluate(model, tokenizer, grounded):
    model.eval()
    results = []
    for index, row in enumerate(HELD):
        ids, _, sources = prompt(tokenizer, row, grounded)
        inputs = torch.tensor([ids], device="cuda")
        output = model.generate(
            inputs,
            attention_mask=torch.ones_like(inputs),
            max_new_tokens=96,
            do_sample=False,
            pad_token_id=tokenizer.eos_token_id,
        )
        raw = tokenizer.decode(output[0, len(ids) :], skip_special_tokens=True)
        reason = None
        try:
            reply, _ = validate(raw, sources)
            behavior = "answer" if reply.answer else "abstain"
        except ValidationError as exc:
            behavior = "invalid"
            reason = sorted({item["type"] for item in exc.errors(include_input=False)})
        except ValueError as exc:
            behavior = "invalid"
            reason = ["citation" if str(exc) == "Unrecognized citation" else "safety"]
        results.append(
            {
                "case": index,
                "behavior": behavior,
                "validation_errors": reason,
                "expected": "answer" if row[1] else "abstain",
            }
        )
    return results
