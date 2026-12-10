import tempfile
import unittest
from pathlib import Path
from a7_dataset.manager import generate_dataset,train_dataset,catalog
from a7_dataset.batch import digest

class ManagerTrainingTests(unittest.TestCase):
    def test_explicit_training_preserves_test_and_versions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            generate_dataset(root,"a","anatomy",size=64,count=10,recipes_only=True)
            test=root/"datasets/a/batch/test.jsonl"
            test.unlink()
            for name in ("run-1","run-2"):
                result=train_dataset(root,"a",name,epochs=1,batch_size=3,threads=1)
                self.assertEqual(result["status"],"completed")
                self.assertFalse(result["test_evaluated"])
                self.assertFalse(result["promotion_approved"])
                weights=root/"runs"/name/"model/weights.npz"
                self.assertEqual(result["weights_sha256"],digest(weights.read_bytes()))
            self.assertEqual(len(catalog(root)["runs"]),2)
            with self.assertRaises(FileExistsError):
                train_dataset(root,"a","run-1")
            self.assertFalse(test.exists())
