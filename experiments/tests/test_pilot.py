import tempfile
from unittest.mock import patch
import unittest
from pathlib import Path

import numpy as np
import torch

from a7_dataset.batch import generate, digest
from a7_dataset.supervised import export_supervised
from experiments.primitive_pilot import train, masked_loss, features

class PilotTests(unittest.TestCase):
    def test_circular_masked_loss(self):
        p = torch.zeros((1,11))
        t = p.clone()
        m = torch.ones_like(p, dtype=torch.bool)
        p[0,3], t[0,3] = -1, 1
        p[0,10] = 1
        m[0,10] = False
        self.assertAlmostEqual(float(masked_loss(p,t,m)), 0.)

    def test_config_has_no_arbitrary_upper_ceiling(self):
        # Stop before opening corpus; valid positive settings reach input loading.
        with patch("experiments.primitive_pilot.read_small", side_effect=FileNotFoundError):
            with self.assertRaises(FileNotFoundError):
                train("missing", "unused-output", epochs=501, batch_size=1025, threads=9)
        with self.assertRaises(ValueError):
            train("missing", "unused-output", epochs=0)

    def test_smoke_no_test_read_and_weights(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            groups = {}
            for split, seed in (("train", 8101), ("validation", 8102), ("test", 8103)):
                path = root/split
                generate(path, 20, seed, 64, recipes_only=True, profile="extended")
                groups[split] = [path]
            export_supervised([], root/"corpus", groups)
            (root/"corpus"/"test.jsonl").unlink()
            report = train(root/"corpus", root/"run", epochs=2, batch_size=8, threads=1)
            self.assertEqual(report["train_samples"], 12)
            self.assertEqual(report["validation_samples"], 12)
            self.assertFalse(report["test_evaluated"])
            self.assertFalse(report["promotion_approved"])
            self.assertEqual(len(report["training_loss"]), 2)
            self.assertEqual(report["config"]["threads"], 1)
            self.assertGreaterEqual(report["process_metrics"]["cpu_seconds"], 0)
            self.assertGreaterEqual(report["process_metrics"]["wall_seconds"], report["training_seconds"])
            for key in ("neural", "retrieval_baseline"):
                metrics = report[key]
                self.assertEqual(metrics["rendered"] + metrics["rejected"], 12)
                self.assertTrue(0 <= metrics["mask_iou_all_invalid_zero"] <= 1)
            weights = root/"run"/"weights.npz"
            self.assertEqual(digest(weights.read_bytes()), report["weights_sha256"])
            with np.load(weights, allow_pickle=False) as data:
                self.assertEqual(len(data.files), 6)
                self.assertTrue(all(np.isfinite(data[k]).all() for k in data.files))
            with self.assertRaises(FileExistsError):
                train(root/"corpus", root/"run", epochs=1)
