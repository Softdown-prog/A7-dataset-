"""Opt-in PyTorch pilot: structured attributes -> bounded primitive parameters."""
import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
import math
from pathlib import Path
import platform
try:
    import resource
except ImportError:
    resource = None
import shutil
import tempfile
import time

import numpy as np
import torch
from torch import nn

from a7_dataset.audit import read_small
from a7_dataset.baseline import corpus_rows, RetrievalBaseline, compare_render
from a7_dataset.batch import json_bytes, digest
from a7_dataset.commands import decode
from a7_dataset.geometry import EXTENDED_SPLITS
from a7_dataset.materials import MATERIALS
from a7_dataset.primitive_vector import FIELDS, active_mask, normalize, reconstruct, validate_attributes
from a7_dataset.render import render
from a7_dataset.supervised import condition

SCHEMA = "A7_PRIMITIVE_MLP_V1"
CATEGORIES = tuple(EXTENDED_SPLITS)
MATERIAL_NAMES = ("none", *MATERIALS)
ASPECTS = ("wide", "balanced", "tall")
RELIEFS = ("low", "medium", "high")
WIDTH = len(CATEGORIES) + len(MATERIAL_NAMES) + len(ASPECTS) + len(RELIEFS) + 4
HIDDEN = 64

def features(attrs):
    validate_attributes(attrs)
    # No target, sample ID, generator seed or held-out statistics.
    return np.asarray(
        [float(attrs["category"] == c) for c in CATEGORIES]
        + [float(attrs.get("material", "none") == m) for m in MATERIAL_NAMES]
        + [float(attrs["aspect"] == a) for a in ASPECTS]
        + [float(attrs["relief"] == r) for r in RELIEFS]
        + [(attrs["canvas"] - 32) / 224]
        + [c / 255 for c in attrs["color"]], dtype=np.float32)

def build_model():
    return nn.Sequential(nn.Linear(WIDTH, HIDDEN), nn.GELU(),
                         nn.Linear(HIDDEN, HIDDEN), nn.GELU(),
                         nn.Linear(HIDDEN, len(FIELDS)), nn.Tanh())

def load_split(root, split):
    result, skipped = [], 0
    for row in corpus_rows(root, split):
        attrs = row["input"]["attributes"]
        if attrs["kind"] != "primitive":
            skipped += 1
            continue
        target = normalize(row["target"]["recipe"])
        reconstruct(attrs, target["values"])
        result.append(row)
    if not result:
        raise ValueError("no primitive samples in split")
    return result, skipped

def tensors(rows):
    inputs, values, masks = [], [], []
    for row in rows:
        attrs = row["input"]["attributes"]
        target = normalize(row["target"]["recipe"])
        inputs.append(features(attrs))
        values.append(target["values"])
        masks.append(target["active_mask"])
    return (torch.from_numpy(np.stack(inputs)),
            torch.tensor(values, dtype=torch.float32),
            torch.tensor(masks, dtype=torch.bool))

def masked_loss(pred, target, mask):
    delta = pred - target
    # Circular angle/azimuth/phase have period 2 in normalized coordinates.
    circular = torch.tensor([k in ("angle", "light_azimuth", "phase") for k in FIELDS],
                            device=pred.device)
    error = torch.where(circular, 1 - torch.cos(math.pi * delta), delta.square())
    return (error * mask).sum() / mask.sum().clamp_min(1)

def evaluate_predictions(rows, predictor):
    totals = Counter()
    failures = Counter()
    sums = Counter()
    family_totals = {}
    previews = []
    for row in rows:
        attrs = row["input"]["attributes"]
        family = attrs["category"]
        stats = family_totals.setdefault(family, Counter())
        totals["total"] += 1
        stats["total"] += 1
        try:
            recipe = predictor(attrs)
            if recipe is None:
                failures["no_candidate"] += 1
                continue
            metrics = compare_render(recipe, row["target"]["recipe"])
            match = condition(recipe)["attributes"] == attrs
        except (ValueError, KeyError, TypeError, IndexError) as exc:
            failures[str(exc)[:160] or type(exc).__name__] += 1
            continue
        totals["rendered"] += 1
        stats["rendered"] += 1
        totals["condition_match"] += int(match)
        stats["condition_match"] += int(match)
        sums.update(metrics)
        if match:
            totals["matched"] += 1
            sums["matched_iou"] += metrics["mask_iou"]
        if len(previews) < 6:
            previews.append((row["sample_id"], recipe))
    n, rendered = totals["total"], totals["rendered"]
    report = {"total": n, "rendered": rendered, "rejected": n-rendered,
              "coverage": rendered/n,
              "condition_match_rate_all": totals["condition_match"]/n,
              "mask_iou_all_invalid_zero": sums["mask_iou"]/n,
              "condition_matched_iou_all": sums["matched_iou"]/n,
              "mask_iou_rendered": sums["mask_iou"]/rendered if rendered else None,
              "rgba_mae_rendered": sums["rgba_mae"]/rendered if rendered else None,
              "failure_reasons": dict(failures), "families": {k: dict(v) for k,v in family_totals.items()}}
    return report, previews

def predict(model, attrs):
    with torch.no_grad():
        result = model(torch.from_numpy(features(attrs)).unsqueeze(0))[0].cpu().numpy()
    result = np.where(active_mask(attrs), result, 0.)
    return reconstruct(attrs, result)

def train(corpus, output, epochs=25, batch_size=64, seed=729, threads=None):
    if epochs < 1 or batch_size < 1 or (threads is not None and threads < 1) or not 0 <= seed < 2**32:
        raise ValueError("invalid pilot configuration")
    process_start = time.process_time()
    run_start = time.perf_counter()
    root, output = Path(corpus), Path(output)
    if output.exists():
        raise FileExistsError(output)
    meta = json.loads(read_small(root / "corpus.json"))
    if meta["evaluation"] != "seed_group_in_domain":
        raise ValueError("pilot requires the in-domain corpus")
    training, skipped_train = load_split(root, "train")
    validation, skipped_val = load_split(root, "validation")
    train_ids = {r["sample_id"] for r in training}
    if train_ids.intersection(r["sample_id"] for r in validation):
        raise ValueError("sample leakage")
    if {r["input"]["attributes"]["category"] for r in training} != {r["input"]["attributes"]["category"] for r in validation}:
        raise ValueError("primitive categories differ between splits")
    if threads is not None:
        torch.set_num_threads(threads)
    threads = torch.get_num_threads()
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True)
    model = build_model()
    optimizer = torch.optim.AdamW(model.parameters(), lr=.001)
    x, y, mask = tensors(training)
    # Validation is evaluated once after fixed epochs; no test file is opened.
    generator = torch.Generator().manual_seed(seed)
    history = []
    start = time.perf_counter()
    for epoch in range(epochs):
        model.train()
        loss_sum, active = 0., 0
        for indices in torch.randperm(len(x), generator=generator).split(batch_size):
            optimizer.zero_grad(set_to_none=True)
            loss = masked_loss(model(x[indices]), y[indices], mask[indices])
            if not torch.isfinite(loss):
                raise ValueError("nonfinite training loss")
            loss.backward()
            optimizer.step()
            weight = int(mask[indices].sum())
            loss_sum += float(loss.detach()) * weight
            active += weight
        history.append(loss_sum / active)
    train_seconds = time.perf_counter()-start
    model.eval()
    neural, examples = evaluate_predictions(validation, lambda attrs: predict(model, attrs))
    baseline = RetrievalBaseline(training)
    def retrieve(attrs):
        program = baseline.predict(attrs)
        return decode(program) if program is not None else None
    reference, _ = evaluate_predictions(validation, retrieve)
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".a7-pilot-", dir=output.parent))
    try:
        # Store plain arrays only, never a pickle-backed checkpoint.
        np.savez_compressed(stage / "weights.npz",
                            **{k: v.detach().cpu().numpy() for k,v in model.state_dict().items()})
        previews = []
        for i, (sample_id, recipe) in enumerate(examples):
            png, _ = render(recipe)
            name = f"prediction-{i:02d}.png"
            (stage/name).write_bytes(png)
            previews.append({"sample_id": sample_id, "image": name,
                             "image_sha256": digest(png), "recipe": recipe})
        report = {"schema": SCHEMA, "evaluation": meta["evaluation"], "input_mode": "attributes",
                  "architecture": {"input": WIDTH, "hidden": [HIDDEN,HIDDEN], "output": len(FIELDS)},
                  "feature_order": {"categories": list(CATEGORIES), "materials": list(MATERIAL_NAMES),
                                    "aspects": list(ASPECTS), "reliefs": list(RELIEFS),
                                    "numeric": ["canvas", "red", "green", "blue"]},
                  "target_fields": list(FIELDS),
                  "config": {"epochs": epochs, "batch_size": batch_size, "seed": seed,
                             "threads": threads, "learning_rate": .001, "device": "cpu"},
                  "environment": {"python": platform.python_version(), "torch": str(torch.__version__),
                                  "numpy": np.__version__},
                  "source_sha256": {s: meta["splits"][s]["sha256"] for s in ("train","validation")},
                  "train_samples": len(training), "validation_samples": len(validation),
                  "skipped_compositions": {"train": skipped_train, "validation": skipped_val},
                  "training_loss": history, "training_seconds": train_seconds,
                  "process_metrics": {"wall_seconds": time.perf_counter() - run_start,
                                      "cpu_seconds": time.process_time() - process_start,
                                      "peak_rss_bytes": (resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
                                                         if resource is not None and platform.system() == "Linux" else None)},
                  "neural": neural, "retrieval_baseline": reference, "predictions": previews,
                  "weights_sha256": digest((stage/"weights.npz").read_bytes()),
                  "test_evaluated": False, "art_approved": False, "promotion_approved": False}
        (stage/"report.json").write_bytes(json_bytes(report)+b"\n")
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)
        return report
    finally:
        if stage.exists():
            shutil.rmtree(stage)

def main():
    parser = argparse.ArgumentParser(description="A7 optional primitive training pilot")
    parser.add_argument("--corpus", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--epochs", type=int, default=25)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--seed", type=int, default=729)
    parser.add_argument("--threads", type=int, default=None, help="optional thread count; default uses PyTorch runtime configuration")
    args = parser.parse_args()
    try:
        report = train(args.corpus, args.output, args.epochs, args.batch_size, args.seed, args.threads)
        print(json.dumps(report))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.exit(2, f"error: {exc}\n")

if __name__ == "__main__":
    main()
