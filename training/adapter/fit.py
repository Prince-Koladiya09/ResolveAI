import torch
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from transformers import AutoModelForCausalLM, BitsAndBytesConfig

from training.adapter.checkpoint import BASE
from training.adapter.evaluate import prompt
from training.adapter.examples import TRAIN


def base():
    config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.float16,
        bnb_4bit_use_double_quant=True,
    )
    model = AutoModelForCausalLM.from_pretrained(
        BASE,
        local_files_only=True,
        use_safetensors=True,
        quantization_config=config,
        device_map={"": 0},
        dtype=torch.float16,
    )
    return prepare_model_for_kbit_training(model, use_gradient_checkpointing=False)


def batch(tokenizer, row):
    ids, target, _ = prompt(tokenizer, row)
    answer = tokenizer.encode(target, add_special_tokens=False) + [
        tokenizer.eos_token_id
    ]
    if len(ids) + len(answer) > 512:
        raise ValueError("Sequence exceeds limit")
    return {
        "input_ids": torch.tensor([ids + answer], device="cuda"),
        "labels": torch.tensor([[-100] * len(ids) + answer], device="cuda"),
    }


def fit(model, tokenizer, rows):
    wrapped = get_peft_model(
        model,
        LoraConfig(
            r=8,
            lora_alpha=16,
            lora_dropout=0.05,
            target_modules=["q_proj", "v_proj"],
            task_type="CAUSAL_LM",
        ),
    )
    optimizer = torch.optim.AdamW(
        [p for p in wrapped.parameters() if p.requires_grad], lr=2e-4
    )
    wrapped.train()
    losses = []
    for row in rows:
        optimizer.zero_grad(set_to_none=True)
        loss = wrapped(**batch(tokenizer, row), use_cache=False).loss
        loss.backward()
        torch.nn.utils.clip_grad_norm_(
            wrapped.parameters(), 1.0, error_if_nonfinite=True
        )
        optimizer.step()
        losses.append(loss.item())
    return wrapped, losses


@torch.no_grad()
def probe(model, tokenizer):
    model.eval()
    return model(**batch(tokenizer, TRAIN[0])).loss.item()
