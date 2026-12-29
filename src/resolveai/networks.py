from hashlib import sha256
from pathlib import Path

PINS = {
    "encoder": [
        "sentence-transformers/all-MiniLM-L6-v2",
        "1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
        "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21",
        "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
    ],
    "reranker": [
        "cross-encoder/ms-marco-MiniLM-L-6-v2",
        "233902d25c440f23af6f7d6e94d2946bac0bee0a",
        "c80a8b34256ea453093d612e3ac48d3d965a0c0a48c7906709af8b8e28461bf9",
        "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
    ],
}


def verified(root, name, download=False):
    repo, revision, model_digest, token_digest = PINS[name]
    folder = Path(root) / "retrieval" / name
    for remote, filename, digest in [
        ("onnx/model_quint8_avx2.onnx", "model.onnx", model_digest),
        ("tokenizer.json", "tokenizer.json", token_digest),
    ]:
        path = folder / filename
        if download and not path.exists():
            import httpx

            data = (
                httpx.get(
                    f"https://huggingface.co/{repo}/resolve/{revision}/{remote}",
                    follow_redirects=True,
                    timeout=120,
                )
                .raise_for_status()
                .content
            )
            if sha256(data).hexdigest() != digest:
                raise ValueError("Model download checksum mismatch")
            folder.mkdir(exist_ok=True, parents=True)
            path.write_bytes(data)
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Model file checksum mismatch")
    return folder


def windows(tokens, limit, overlap=32):
    if not tokens or limit <= overlap:
        raise ValueError("Invalid token window")
    for start in range(0, len(tokens), limit - overlap):
        yield tokens[start : start + limit]
        if start + limit >= len(tokens):
            break


class Network:
    def __init__(self, root, name):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        folder = verified(root, name)
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        opts.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            str(folder / "model.onnx"), opts, providers=["CPUExecutionProvider"]
        )

    def run(self, a, b=None):
        import numpy as np

        ids = [101, *a, 102]
        types = [0] * len(ids)
        if b is not None:
            ids.extend([*b, 102])
            types.extend([1] * (len(b) + 1))
        feeds = {
            "input_ids": ids,
            "token_type_ids": types,
            "attention_mask": [1] * len(ids),
        }
        return self.session.run(
            None,
            {
                x.name: np.array([feeds[x.name]], dtype=np.int64)
                for x in self.session.get_inputs()
            },
        )[0][0]

    def ids(self, value):
        return self.tokenizer.encode(value, add_special_tokens=False).ids

    def embed(self, value):
        import numpy as np

        means = [self.run(part).mean(axis=0) for part in windows(self.ids(value), 254)]
        vector = np.mean(means, axis=0)
        return (vector / np.linalg.norm(vector)).tolist()

    def score(self, query, passage):
        return max(
            float(self.run(a, b).item())
            for a in windows(self.ids(query), 192)
            for b in windows(self.ids(passage), 509 - len(a))
        )


if __name__ == "__main__":
    for component in PINS:
        verified("artifacts", component, download=True)
        print("Verified", component)
