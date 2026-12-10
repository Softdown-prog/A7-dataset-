"""Export bounded primitive targets for a small, separate neural experiment."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile

from .audit import read_small
from .baseline import corpus_rows
from .batch import digest, json_bytes
from .primitive_vector import SCHEMA, FIELDS, BOUNDS, normalize, reconstruct

def export_vectors(corpus, output, split="train", allow_test=False):
    if split not in ("train", "validation", "test") or (split == "test" and not allow_test):
        raise ValueError("test requires explicit final-test authorization")
    root, output = Path(corpus), Path(output)
    if output.exists():
        raise FileExistsError(output)
    meta = json.loads(read_small(root / "corpus.json"))
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".a7-vectors-", dir=output.parent))
    count, skipped = 0, 0
    checks = sha256()
    try:
        contract = {"schema": SCHEMA, "fields": list(FIELDS), "bounds": [list(b) for b in BOUNDS],
                    "range": [-1, 1], "inactive_value": 0, "target_dtype": "float32"}
        raw_contract = json_bytes(contract) + b"\n"
        (stage / "vector-contract.json").write_bytes(raw_contract)
        with (stage / "vectors.jsonl").open("wb") as stream:
            for row in corpus_rows(root, split):
                attrs = row["input"]["attributes"]
                if attrs["kind"] != "primitive":
                    skipped += 1
                    continue
                target = normalize(row["target"]["recipe"])
                reconstruct(attrs, target["values"])
                line = json_bytes({"schema": SCHEMA, "sample_id": row["sample_id"], "split": split,
                                   "input": row["input"], "target": target}) + b"\n"
                stream.write(line)
                checks.update(line)
                count += 1
        if not count:
            raise ValueError("no supported primitive samples")
        report = {"schema": SCHEMA, "split": split, "count": count,
                  "skipped_compositions": skipped, "source_sha256": meta["splits"][split]["sha256"],
                  "vectors_sha256": checks.hexdigest(), "contract_sha256": digest(raw_contract),
                  "evaluation": meta["evaluation"], "training_approved": False, "art_approved": False}
        (stage / "vectors-meta.json").write_bytes(json_bytes(report) + b"\n")
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)
        return report
    finally:
        if stage.exists():
            shutil.rmtree(stage)
