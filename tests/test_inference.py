import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from a7_dataset.batch import digest, recipe_for
from a7_dataset.inference import SHAPES, PrimitiveModel, export_prediction
from a7_dataset.model_contract import SCHEMA, architecture, feature_order
from a7_dataset.primitive_vector import FIELDS, normalize
from a7_dataset.supervised import condition
from a7_dataset.commands import decode

class InferenceTests(unittest.TestCase):
    def fixture(self, root, legacy=False):
        _, recipe = recipe_for(729, 0, 64)
        attrs = condition(recipe)["attributes"]
        target = np.asarray(normalize(recipe)["values"], dtype=np.float32)
        arrays = {k: np.zeros(shape, dtype=np.float32) for k,shape in SHAPES.items()}
        # Controlled synthetic weights for a deterministic unit test only.
        arrays["4.bias"] = np.arctanh(target)
        np.savez_compressed(root/"weights.npz", **arrays)
        report = {"schema": SCHEMA, "architecture": architecture(), "feature_order": feature_order(),
                  "target_fields": list(FIELDS), "evaluation": "seed_group_in_domain",
                  "weights_sha256": digest((root/"weights.npz").read_bytes()),
                  "neural": {"families": {attrs["category"]: {"total": 1}}}}
        if not legacy:
            report["training_support"] = [[attrs["category"], "none"]]
        (root/"report.json").write_text(json.dumps(report))
        return attrs, report

    def test_candidate_and_rejections(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attrs, _ = self.fixture(root)
            result = export_prediction(root, attrs, root/"out")
            self.assertEqual(result["status"], "candidate")
            self.assertEqual(decode(result["commands"]), result["recipe"])
            self.assertFalse(result["promotion_approved"])
            self.assertEqual(digest((root/"out"/"prediction.png").read_bytes()), result["image_sha256"])
            wrong = dict(attrs, aspect="wide" if attrs["aspect"] != "wide" else "tall")
            self.assertEqual(export_prediction(root, wrong, root/"rejected")["status"], "rejected")
            self.assertFalse((root/"rejected"/"prediction.png").exists())
            self.assertEqual(PrimitiveModel(root).predict(dict(attrs, category="ring"))["status"], "rejected")
            with self.assertRaises(FileExistsError):
                export_prediction(root, attrs, root/"out")

    def test_legacy_and_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attrs, report = self.fixture(root, legacy=True)
            model = PrimitiveModel(root)
            self.assertTrue(model.predict(attrs)["model"]["legacy_material_support_unverified"])
            self.assertEqual(model.predict(dict(attrs, material="wood"))["status"], "rejected")
            report["feature_order"]["categories"].reverse()
            (root/"report.json").write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, "contract"):
                PrimitiveModel(root)
            report["feature_order"] = feature_order()
            (root/"report.json").write_text(json.dumps(report))
            with (root/"weights.npz").open("ab") as stream:
                stream.write(b"corrupt")
            with self.assertRaisesRegex(ValueError, "hash"):
                PrimitiveModel(root)
