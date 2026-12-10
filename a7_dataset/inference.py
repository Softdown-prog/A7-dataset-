"""Read-only experimental primitive inference without importing PyTorch."""
import argparse
from io import BytesIO
import json
import math
from pathlib import Path
import shutil
import tempfile
from zipfile import ZipFile, BadZipFile

import numpy as np

from .audit import read_small
from .batch import digest, json_bytes
from .commands import encode
from .model_contract import (SCHEMA, WIDTH, HIDDEN, CATEGORIES, MATERIAL_NAMES,
                             architecture, feature_order, features, support_key)
from .primitive_vector import FIELDS, active_mask, reconstruct, validate_attributes
from .render import render

RESULT_SCHEMA = "A7_PRIMITIVE_INFERENCE_V1"
SHAPES = {"0.weight": (HIDDEN, WIDTH), "0.bias": (HIDDEN,),
          "2.weight": (HIDDEN, HIDDEN), "2.bias": (HIDDEN,),
          "4.weight": (len(FIELDS), HIDDEN), "4.bias": (len(FIELDS),)}

def gelu(x):
    # PyTorch default GELU uses the exact erf form, not tanh approximation.
    cdf = np.fromiter((.5 * (1 + math.erf(float(v)/math.sqrt(2))) for v in x),
                      dtype=np.float32, count=len(x))
    return x * cdf

class PrimitiveModel:
    def __init__(self, run):
        root = Path(run)
        report_raw = read_small(root/"report.json")
        report = json.loads(report_raw)
        if (report.get("schema") != SCHEMA or report.get("architecture") != architecture()
                or report.get("feature_order") != feature_order()
                or report.get("target_fields") != list(FIELDS)):
            raise ValueError("incompatible model contract")
        if report.get("evaluation") != "seed_group_in_domain":
            raise ValueError("unsupported evaluation protocol")
        self.report_sha256 = digest(report_raw)
        self.weights_sha256 = report.get("weights_sha256")
        raw = read_small(root/"weights.npz")
        if digest(raw) != self.weights_sha256:
            raise ValueError("weights hash mismatch")
        # Exact archive members and decompressed sizes before NumPy parses arrays.
        try:
            with ZipFile(BytesIO(raw)) as archive:
                entries = archive.infolist()
                if len(entries) != len(SHAPES) or {e.filename for e in entries} != {k+".npy" for k in SHAPES}:
                    raise ValueError("unexpected weight archive members")
                for entry in entries:
                    expected = math.prod(SHAPES[entry.filename[:-4]]) * 4
                    if not expected <= entry.file_size <= expected + 1024:
                        raise ValueError("unexpected weight archive size")
            with np.load(BytesIO(raw), allow_pickle=False) as arrays:
                self.weights = {}
                for key, shape in SHAPES.items():
                    value = arrays[key]
                    if value.shape != shape or value.dtype != np.dtype("float32") or not np.isfinite(value).all():
                        raise ValueError("invalid weight array: " + key)
                    value.setflags(write=False)
                    self.weights[key] = value
        except (BadZipFile, EOFError) as exc:
            raise ValueError("invalid weights archive") from exc
        # V0.5.5 reports omit training material combinations. Category coverage
        # is available from validation, which the trainer required to match train.
        support = report.get("training_support")
        self.legacy_support = support is None
        if self.legacy_support:
            families = report["neural"]["families"]
            self.support = {(category, "none") for category in families if category in CATEGORIES}
        else:
            if not isinstance(support, list) or not support:
                raise ValueError("invalid training support")
            self.support = set()
            for pair in support:
                if (not isinstance(pair, list) or len(pair) != 2
                        or pair[0] not in CATEGORIES or pair[1] not in MATERIAL_NAMES):
                    raise ValueError("invalid training support entry")
                self.support.add(tuple(pair))
        if not self.support:
            raise ValueError("no supported categories")

    def forward(self, attrs):
        x = features(attrs)
        with np.errstate(over="raise", invalid="raise"):
            for layer in ("0", "2", "4"):
                x = self.weights[layer+".weight"] @ x + self.weights[layer+".bias"]
                if layer != "4":
                    x = gelu(x)
            result = np.where(active_mask(attrs), np.tanh(x), np.float32(0))
        if not np.isfinite(result).all():
            raise ValueError("nonfinite prediction")
        return result

    def predict(self, attrs):
        validate_attributes(attrs)
        result = {"schema": RESULT_SCHEMA, "input": attrs,
                  "model": {"schema": SCHEMA, "weights_sha256": self.weights_sha256,
                            "report_sha256": self.report_sha256,
                            "legacy_material_support_unverified": self.legacy_support},
                  "art_approved": False, "promotion_approved": False}
        if support_key(attrs) not in self.support:
            return {**result, "status": "rejected", "reason": "unsupported_training_category_or_material"}
        try:
            values = self.forward(attrs)
            result["prediction"] = {"fields": list(FIELDS), "values": values.tolist(),
                                    "active_mask": active_mask(attrs)}
            recipe = reconstruct(attrs, values)
        except (ValueError, FloatingPointError) as exc:
            return {**result, "status": "rejected", "reason": str(exc)}
        return {**result, "status": "candidate", "recipe": recipe,
                "commands": encode(recipe)}

def export_prediction(run, attrs, output):
    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    result = PrimitiveModel(run).predict(attrs)
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".a7-inference-", dir=output.parent))
    try:
        if result["status"] == "candidate":
            png, _ = render(result["recipe"])
            (stage/"prediction.png").write_bytes(png)
            result["image_sha256"] = digest(png)
            (stage/"recipe.json").write_bytes(json_bytes(result["recipe"])+b"\n")
            (stage/"commands.json").write_bytes(json_bytes(result["commands"])+b"\n")
        (stage/"result.json").write_bytes(json_bytes(result)+b"\n")
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)
        return result
    finally:
        if stage.exists():
            shutil.rmtree(stage)

def main():
    parser = argparse.ArgumentParser(description="Experimental CPU primitive inference")
    parser.add_argument("--model-run", required=True)
    parser.add_argument("--attributes", required=True, help="JSON file with structured primitive attributes")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        attrs = json.loads(read_small(Path(args.attributes)))
        result = export_prediction(args.model_run, attrs, args.output)
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result["status"] == "candidate" else 3
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.exit(2, f"error: {exc}\n")

if __name__ == "__main__":
    raise SystemExit(main())
