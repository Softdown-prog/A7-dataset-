"""Train-only retrieval reference, with explicit out-of-domain abstention."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from copy import deepcopy

import numpy as np

from .audit import read_small, MAX_ROWS
from .batch import digest, json_bytes
from .commands import encode, decode
from .supervised import condition
from .geometry import EXTENDED_SPLITS, OBJECT_SPLITS
from .render import render

def corpus_rows(root, split):
    root = Path(root)
    meta = json.loads(read_small(root / "corpus.json"))
    if meta["schema"] != "A7_SUPERVISED_CORPUS_V1" or split not in ("train", "validation", "test"):
        raise ValueError("invalid corpus or split")
    mode = meta.get("evaluation", "family_ood")
    if mode not in ("family_ood", "seed_group_in_domain"):
        raise ValueError("unknown evaluation protocol")
    if mode == "seed_group_in_domain":
        groups = meta["seed_groups"]
        if set(groups) != {"train", "validation", "test"}:
            raise ValueError("missing seed groups")
        flat = [g for values in groups.values() for g in values]
        if (any(type(g) is not int for g in flat) or len(set(flat)) != len(flat)
                or not all(groups.values())):
            raise ValueError("invalid or overlapping seed groups")
        known = {**EXTENDED_SPLITS, **OBJECT_SPLITS}
        allowed = set(meta["splits"]["train"]["families"])
        if (not allowed or any(known.get(f) != "train" for f in allowed)
                or any(set(v["families"]) != allowed for v in meta["splits"].values())):
            raise ValueError("invalid in-domain families")
    info = meta["splits"][split]
    expected = info["count"]
    if type(expected) is not int or not 1 <= expected <= MAX_ROWS:
        raise ValueError("invalid split count")
    checks = sha256()
    seen, families = set(), Counter()
    with (root / f"{split}.jsonl").open("rb") as stream:
        while line := stream.readline(65537):
            if len(line) > 65536 or len(seen) >= expected:
                raise ValueError("split exceeds bounds")
            checks.update(line)
            row = json.loads(line)
            recipe = row["target"]["recipe"]
            key = row["sample_id"]
            if (row["schema"] != "A7_SUPERVISED_DRAW_V1" or row["split"] != split
                    or digest(json_bytes(recipe)) != key or key in seen
                    or row["input"] != condition(recipe)):
                raise ValueError("invalid supervised sample")
            if mode == "seed_group_in_domain" and row["provenance"].get("generator_seed_group") not in groups[split]:
                raise ValueError("sample outside declared seed group")
            seen.add(key)
            families[recipe["formula"]] += 1
            yield row
    if len(seen) != expected or checks.hexdigest() != info["sha256"] or dict(families) != info["families"]:
        raise ValueError("split integrity mismatch")

def group_key(attrs):
    # Do not use ID, seed, provenance or target geometry as features.
    return (attrs["kind"], attrs["category"], attrs["canvas"],
            attrs.get("variant"), attrs.get("material"), tuple(attrs.get("materials", ())))

class RetrievalBaseline:
    def __init__(self, training_rows):
        self.groups = defaultdict(list)
        self.families = set()
        self.sample_ids = set()
        for row in training_rows:
            if row["split"] != "train":
                raise ValueError("only train rows may fit baseline")
            attrs = row["input"]["attributes"]
            self.families.add(attrs["category"])
            self.sample_ids.add(row["sample_id"])
            self.groups[group_key(attrs)].append((attrs, row["sample_id"], encode(row["target"]["recipe"])))

    def predict(self, attrs):
        candidates = self.groups.get(group_key(attrs))
        if not candidates:
            return None
        def score(item):
            other, key, _ = item
            distance = sum(attrs.get(k) != other.get(k) for k in ("aspect", "relief"))
            if "color" in attrs:
                distance += sum((a-b)**2 for a,b in zip(attrs["color"], other["color"])) / (3*255**2)
            return distance, key
        # The returned program is a retrieved training example, not novel authorship.
        return deepcopy(min(candidates, key=score)[2])

def compare_render(predicted, target):
    _, a = render(predicted)
    _, b = render(target)
    am, bm = a[..., 3] > 0, b[..., 3] > 0
    union = am | bm
    return {"mask_iou": float((am & bm).sum() / union.sum()),
            "rgba_mae": float(np.abs(a.astype(float) - b.astype(float))[union].mean() / 255)}

def evaluate(root, split="validation", allow_test=False):
    if split not in ("validation", "test") or (split == "test" and not allow_test):
        raise ValueError("test requires explicit final-test authorization")
    meta = json.loads(read_small(Path(root) / "corpus.json"))
    mode = meta.get("evaluation", "family_ood")
    model = RetrievalBaseline(corpus_rows(root, "train"))
    total, covered, exact_condition = 0, 0, 0
    sums = Counter()
    per_family = defaultdict(Counter)
    for row in corpus_rows(root, split):
        attrs = row["input"]["attributes"]
        family = attrs["category"]
        total += 1
        per_family[family]["total"] += 1
        if row["sample_id"] in model.sample_ids:
            raise ValueError("sample leakage from train")
        if mode == "family_ood" and family in model.families:
            raise ValueError("family leakage in OOD evaluation")
        if mode == "seed_group_in_domain" and family not in model.families:
            raise ValueError("unseen category in in-domain evaluation")
        program = model.predict(attrs)
        if program is None:
            continue
        recipe = decode(program)
        covered += 1
        per_family[family]["covered"] += 1
        exact_condition += condition(recipe)["attributes"] == attrs
        sums.update(compare_render(recipe, row["target"]["recipe"]))
    return {"schema": "A7_RETRIEVAL_REPORT_V1", "split": split,
            "method": "train_only_exact_group_retrieval", "evaluation": mode, "total": total,
            "covered": covered, "coverage": covered / total,
            "abstained": total-covered,
            "condition_match_rate_covered": exact_condition / covered if covered else None,
            "render_metrics_covered": {k: v/covered for k,v in sums.items()} if covered else None,
            "families": {k: dict(v) for k,v in per_family.items()},
            "art_approved": False, "training_approved": False}
