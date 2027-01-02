import hashlib
import json
from pathlib import Path


def test_release_evidence():
    report = json.loads(Path("reports/release.json").read_bytes())
    assert report["review"]["human_grounding"] is None
    assert report["review"]["signed"] is False
    assert report["intent"]["name"] == "local-v1"
    for name, digest in report["evidence_sha256"].items():
        data = Path(name).read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(data).hexdigest() == digest
    intent = report["intent"]
    test = json.loads(Path(f"reports/intent-test-{intent['run_id']}.json").read_bytes())
    assert test["checksum"] == intent["checksum"]
    assert test["dataset"] == intent["dataset_hash"]
    assert test["evaluation"] == intent["evaluation"]
    assert test["split"] == "test"
    assert sum(map(sum, test["confusion"])) == test["n"]
    assert abs(test["macro_f1"] - float(intent["test_macro_f1"])) < 1e-10
