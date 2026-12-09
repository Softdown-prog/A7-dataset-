"""Export one integrity-checked split at a time; no fitting on held-out data."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile

from .audit import read_small
from .baseline import corpus_rows
from .batch import digest, json_bytes
from .tokenizer import SCHEMA, VOCAB, NUMERIC_IDS, MAX_TOKENS, pack, unpack, target_tokens, decode_target

def export_tokens(corpus, output, split="train", allow_test=False, input_mode="attributes"):
    if split not in ("train", "validation", "test") or (split == "test" and not allow_test):
        raise ValueError("test requires explicit final-test authorization")
    if input_mode not in ("attributes", "text"):
        raise ValueError("unknown input mode")
    root, output = Path(corpus), Path(output)
    if output.exists():
        raise FileExistsError(output)
    meta = json.loads(read_small(root / "corpus.json"))
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".a7-tokens-", dir=output.parent))
    count, max_input, max_target, numeric = 0, 0, 0, 0
    stream_hash = sha256()
    try:
        vocabulary = {"schema": SCHEMA, "vocabulary": list(VOCAB), "numeric_ids": list(NUMERIC_IDS),
                      "max_tokens": MAX_TOKENS, "numeric_dtype": "float64"}
        vocab_bytes = json_bytes(vocabulary) + b"\n"
        (stage / "vocab.json").write_bytes(vocab_bytes)
        with (stage / "tokens.jsonl").open("wb") as stream:
            for row in corpus_rows(root, split):
                source = row["input"]
                value = source["attributes"] if input_mode == "attributes" else source["instruction"]
                inp = pack(value)
                tgt = target_tokens(row["target"]["recipe"])
                if unpack(inp) != value or decode_target(tgt) != row["target"]["recipe"]:
                    raise ValueError("token roundtrip mismatch")
                record = {"schema": SCHEMA, "sample_id": row["sample_id"], "split": split,
                          "input": inp.as_dict(), "target": tgt.as_dict()}
                line = json_bytes(record) + b"\n"
                stream.write(line)
                stream_hash.update(line)
                count += 1
                max_input = max(max_input, len(inp.ids))
                max_target = max(max_target, len(tgt.ids))
                numeric += sum(t in NUMERIC_IDS for t in tgt.ids)
        report = {"schema": SCHEMA, "split": split, "input_mode": input_mode, "count": count,
                  "source_sha256": meta["splits"][split]["sha256"],
                  "tokens_sha256": stream_hash.hexdigest(), "vocab_sha256": digest(vocab_bytes),
                  "vocab_size": len(VOCAB), "max_input_tokens": max_input,
                  "max_target_tokens": max_target, "target_numeric_tokens": numeric,
                  "training_approved": False, "art_approved": False}
        (stage / "tokens-meta.json").write_bytes(json_bytes(report) + b"\n")
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)
        return report
    finally:
        if stage.exists():
            shutil.rmtree(stage)
