"""Read-only integrity audit for original organic batches (not art approval)."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from .batch import digest, json_bytes
from .maps import encode
from .organic_batch import PROFILES, PROFILE_CONTRACTS

SPLITS = ("train", "validation", "test")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def audit(paths):
    ids, pixels = set(), set()
    families = Counter()
    totals = Counter()
    for path in paths:
        root = Path(path).resolve()

        def read(relative):
            file = root / relative
            require(file.resolve().is_relative_to(root), "path outside batch")
            require(not file.is_symlink(), "symlink not permitted")
            return file.read_bytes()

        report = json.loads(read("batch.json"))
        profiles = [p for p, c in PROFILE_CONTRACTS.items() if c[0] == report["schema"]]
        require(len(profiles) == 1, "unsupported organic batch contract")
        profile = profiles[0]
        module = PROFILES[profile]
        _, sample_schema, material_labels = PROFILE_CONTRACTS[profile]
        require(report["families"] == module.FAMILIES and report["material_labels"] == material_labels,
                "incorrect profile families or materials")
        require(set(report["splits"]) == set(SPLITS), "invalid splits")
        require(type(report["recipes_only"]) is bool, "invalid recipes_only")
        require(report["training_approved"] is False and report["art_approved"] is False,
                "unexpected approval in synthetic batch")
        batch_count = 0
        for split in SPLITS:
            raw = read(split + ".jsonl")
            meta = report["splits"][split]
            require(digest(raw) == meta["sha256"], "manifest hash mismatch: " + split)
            rows = 0
            for line in raw.splitlines():
                row = json.loads(line)
                recipe = row["target"]["recipe"]
                family = recipe["family"]
                require(row["schema"] == sample_schema
                        and row["split"] == split and module.FAMILIES.get(family) == split,
                        "incorrect family split")
                require(row["input"] == {"kind": "organic", "family": family,
                                        "canvas": recipe["size"]}
                        and recipe["size"] == report["size"], "condition mismatch")
                require(row["training_approved"] is False and row["art_approved"] is False,
                        "unexpected sample approval")
                key = digest(json_bytes(recipe))
                require(key == row["sample_id"], "recipe hash mismatch")
                arrays = module.render(recipe)
                pixel = digest(arrays["image"].tobytes())
                require(pixel == row["rgba_sha256"], "raster hash mismatch")
                require(key not in ids and pixel not in pixels,
                        "duplicate organic recipe or raster across batches")
                ids.add(key)
                pixels.add(pixel)
                assets = row["assets"]
                require(set(assets) == (set() if report["recipes_only"] else set(arrays)),
                        "incorrect map set")
                for kind, entry in assets.items():
                    relative = f"assets/{key}-{kind}.png"
                    require(entry["path"] == relative, "unexpected asset path")
                    data = read(relative)
                    require(digest(data) == entry["sha256"], "asset hash mismatch: " + kind)
                    require(data == encode(arrays[kind]), "asset differs from recipe: " + kind)
                rows += 1
                families[family] += 1
            require(rows == meta["count"], "split count mismatch")
            totals[split] += rows
            batch_count += rows
        require(batch_count == report["count"], "batch count mismatch")
        if "review" in report:
            review = report["review"]
            require(not report["recipes_only"] and review["split"] == "train"
                    and review["path"] == "train-review.png",
                    "unexpected review source")
            require(digest(read("train-review.png")) == review["sha256"],
                    "review hash mismatch")
    return {"schema": "A7_ORGANIC_AUDIT_V1", "count": len(ids),
            "splits": dict(totals), "families": dict(families),
            "integrity_verified": True, "art_approved": False,
            "training_approved": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batches", nargs="+")
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.batches), sort_keys=True))
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as exc:
        print("organic audit rejected: " + str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
