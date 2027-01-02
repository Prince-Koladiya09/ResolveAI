"""Fetch only the allowlisted tokenizer, configuration and safetensors."""

import hashlib
from pathlib import Path

REVISION = "12040accade4e8a0f71eabdb258fecc2e7e948be"
BASE = Path("artifacts/distilbert-base")
FILES = {
    "config.json": "150367d8744161cd17b3f6462a14f3a9648752da",
    "tokenizer.json": "949a6f013d67eb8a5b4b5b46026217b888021b88",
    "tokenizer_config.json": "e5c73d8a50df1f56fb5b0b8002d7cf4010afdccb",
    "vocab.txt": "fb140275c155a9c7c5a3b3e0e77a9e839594a938",
    "model.safetensors": "5e3f1108e3cb34ee048634875d8482665b65ac713291a7e32396fb18f6ff0063",
}


def verify(path, digest):
    with path.open("rb") as stream:
        if len(digest) == 64:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        else:
            data = stream.read()
            actual = hashlib.sha1(
                f"blob {len(data)}\0".encode() + data, usedforsecurity=False
            ).hexdigest()
    return actual == digest


def fetch():
    import httpx

    BASE.mkdir(exist_ok=True, parents=True)
    for name, digest in FILES.items():
        target = BASE / name
        if target.exists() and verify(target, digest):
            continue
        temp = target.with_suffix(".part")
        url = f"https://huggingface.co/distilbert/distilbert-base-uncased/resolve/{REVISION}/{name}"
        try:
            with httpx.stream(
                "GET", url, follow_redirects=True, timeout=120
            ) as response:
                response.raise_for_status()
                with temp.open("wb") as stream:
                    for block in response.iter_bytes():
                        stream.write(block)
        except httpx.HTTPError:
            raise RuntimeError("Download failed for " + name) from None
        if not verify(temp, digest):
            raise ValueError("Checksum mismatch for " + name)
        temp.replace(target)
        print("Verified", name, flush=True)


if __name__ == "__main__":
    fetch()
