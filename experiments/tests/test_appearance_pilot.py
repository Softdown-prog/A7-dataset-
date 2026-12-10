import tempfile
import unittest
from pathlib import Path
import numpy as np
from a7_dataset.appearance_batch import generate
from a7_dataset.batch import digest
from experiments.appearance_pilot import train

class AppearancePilotTests(unittest.TestCase):
    def test_smoke(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            generate(root/"batch",15,729,96,recipes_only=True)
            (root/"batch/test.jsonl").unlink()
            r=train(root/"batch",root/"run",epochs=2,batch_size=3,threads=1)
            self.assertEqual(r["train_samples"],9)
            self.assertEqual(r["validation_samples"],3)
            self.assertEqual(r["parameters"],22695)
            self.assertFalse(r["test_evaluated"])
            self.assertFalse(r["promotion_approved"])
            for name in ("neural","style_mean_baseline"):
                self.assertEqual(r[name]["valid"]+r[name]["rejected"],3)
            self.assertEqual(r["style_mean_baseline"]["valid"],3)
            self.assertTrue(np.isfinite(r["training_loss"]).all())
            self.assertEqual(digest((root/"run/weights.npz").read_bytes()),r["weights_sha256"])
