import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import torch

from a7_dataset.batch import digest, recipe_for
from a7_dataset.inference import PrimitiveModel
from a7_dataset.model_contract import SCHEMA, architecture, feature_order, features
from a7_dataset.primitive_vector import FIELDS, active_mask
from a7_dataset.supervised import condition
from experiments.primitive_pilot import build_model

class InferenceParityTests(unittest.TestCase):
    def test_pytorch_numpy_parity(self):
        torch.manual_seed(729)
        model = build_model().eval()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            np.savez_compressed(root/"weights.npz", **{k: v.detach().numpy() for k,v in model.state_dict().items()})
            report = {"schema": SCHEMA, "architecture": architecture(), "feature_order": feature_order(),
                      "target_fields": list(FIELDS), "evaluation": "seed_group_in_domain",
                      "weights_sha256": digest((root/"weights.npz").read_bytes()),
                      "training_support": [["ellipsoid", "none"]]}
            (root/"report.json").write_text(json.dumps(report))
            loaded = PrimitiveModel(root)
            for materials in (False, True):
                for i in range(10):
                    _, recipe = recipe_for(729, i, 64, "extended", materials)
                    attrs = condition(recipe)["attributes"]
                    with torch.no_grad():
                        expected = model(torch.from_numpy(features(attrs)).unsqueeze(0))[0].numpy()
                    expected = np.where(active_mask(attrs), expected, 0.)
                    np.testing.assert_allclose(loaded.forward(attrs), expected, atol=2e-6, rtol=1e-5)
