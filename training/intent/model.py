import torch
from transformers import DistilBertForSequenceClassification, DistilBertTokenizerFast

from training.common import Adapter


class Intent(Adapter):
    def __init__(self, folder, device="cpu"):
        super().__init__(folder)
        self.device = device
        self.model = (
            DistilBertForSequenceClassification.from_pretrained(
                folder, local_files_only=True, use_safetensors=True
            )
            .to(device)
            .eval()
        )
        self.tokenizer = DistilBertTokenizerFast.from_pretrained(
            folder, local_files_only=True
        )
        if list(self.model.config.id2label.values()) != self.p["labels"]:
            raise ValueError("Label order mismatch")

    @torch.inference_mode()
    def scores(self, value):
        inputs = self.tokenizer(
            value, return_tensors="pt", truncation=True, max_length=128
        )
        return self.model(**inputs.to(self.device)).logits[0].cpu().tolist()
