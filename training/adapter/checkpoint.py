import hashlib
from pathlib import Path

BASE = Path("artifacts/qlora-base")
ADAPTER = Path("artifacts/qlora-smoke")
REVISION = "7ae557604adf67be50417f59c2c2f167def9a775"
DIGEST = "fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe"


def verify():
    with (BASE / "model.safetensors").open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != DIGEST:
            raise ValueError("Checkpoint integrity failure")


def preflight():
    import torch

    verify()
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable")
    free, total = torch.cuda.mem_get_info()
    if free < 2**30:
        raise RuntimeError("Insufficient memory for checkpoint and runtime")
    return {
        "device": torch.cuda.get_device_name(),
        "free": free,
        "total": total,
        "revision": REVISION,
        "quantization": "nf4-double",
    }
