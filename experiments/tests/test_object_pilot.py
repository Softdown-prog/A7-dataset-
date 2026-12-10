import tempfile
import unittest
from pathlib import Path
import numpy as np
from a7_dataset.batch import generate,digest
from a7_dataset.supervised import export_supervised
from experiments.object_pilot import train

class ObjectPilotTests(unittest.TestCase):
    def test_smoke(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            groups={}
            for split,seed in (("train",8101),("validation",8102),("test",8103)):
                p=root/split
                generate(p,12,seed,96,recipes_only=True,profile="objects-v2")
                groups[split]=[p]
            export_supervised([],root/"corpus",groups)
            (root/"corpus"/"test.jsonl").unlink()
            report=train(root/"corpus",root/"run",epochs=2,batch_size=4,threads=1)
            self.assertEqual(report["train_samples"],8)
            self.assertEqual(report["validation_samples"],8)
            self.assertFalse(report["test_evaluated"])
            self.assertFalse(report["promotion_approved"])
            for name in ("neural","retrieval_baseline"):
                m=report[name]
                self.assertEqual(m["rendered"]+m["rejected"],8)
                self.assertTrue(0<=m["mask_f1_all_invalid_zero"]<=1)
            weights=root/"run"/"weights.npz"
            self.assertEqual(digest(weights.read_bytes()),report["weights_sha256"])
            with np.load(weights,allow_pickle=False) as arrays:
                self.assertTrue(all(np.isfinite(arrays[k]).all() for k in arrays.files))
