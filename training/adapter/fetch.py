import httpx

from training.adapter.checkpoint import BASE, REVISION, verify


def download():
    BASE.mkdir(parents=True, exist_ok=True)
    for name in [
        "config.json",
        "generation_config.json",
        "tokenizer_config.json",
        "tokenizer.json",
        "merges.txt",
        "vocab.json",
        "LICENSE",
        "model.safetensors",
    ]:
        dest = BASE / name
        tmp = BASE / (name + ".part")
        url = f"https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct/resolve/{REVISION}/{name}"
        try:
            with httpx.stream(
                "GET", url, timeout=180, follow_redirects=True
            ) as response:
                response.raise_for_status()
                with tmp.open("wb") as f:
                    for block in response.iter_bytes():
                        f.write(block)
        except httpx.HTTPError:
            raise RuntimeError("Download failed for " + name) from None
        tmp.replace(dest)
    verify()


if __name__ == "__main__":
    download()
