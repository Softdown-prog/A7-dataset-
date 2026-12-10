import tempfile
import unittest
from pathlib import Path
import numpy as np
from a7_dataset.anatomy_batch import generate
from a7_dataset.batch import digest
from experiments.anatomy_pilot import train

class AnatomyPilotTests(unittest.TestCase):
    def test_smoke_without_test(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            generate(root/"batch",10,729,96,recipes_only=True)
            (root/"batch"/"test.jsonl").unlink()
            report=train(root/"batch",root/"run",epochs=2,batch_size=3,threads=1)
            self.assertEqual(report["train_samples"],6)
            self.assertEqual(report["validation_samples"],2)
            self.assertEqual(report["validation_families"],["compact"])
            self.assertFalse(report["test_evaluated"])
            self.assertFalse(report["raster_evaluated"])
            self.assertFalse(report["promotion_approved"])
            for name in ("neural","nearest_baseline","mean_nearest_baseline"):
                m=report[name]
                self.assertEqual(m["valid"]+m["rejected"],2)
                self.assertEqual(m["valid"],2)
                self.assertTrue(all(np.isfinite(v) for v in m["errors_valid_only"].values()))
            weights=root/"run"/"weights.npz"
            self.assertEqual(digest(weights.read_bytes()),report["weights_sha256"])
            with np.load(weights,allow_pickle=False) as arrays:
                self.assertEqual(len(arrays.files),6)
                self.assertTrue(all(np.isfinite(arrays[k]).all() for k in arrays.files))
            with self.assertRaises(FileExistsError):
                train(root/"batch",root/"run")
