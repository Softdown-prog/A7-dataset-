import tempfile
import unittest
from pathlib import Path
import numpy as np
from a7_dataset.appearance_batch import generate,sample
from a7_dataset.appearance_vector import normalize,reconstruct,features,OUTPUT_WIDTH
from a7_dataset.appearance_export import export_vectors

class AppearanceVectorTests(unittest.TestCase):
    def test_roundtrip(self):
        for i in range(15):
            row,_=sample(729,i,96)
            t=row["target"]
            v,c,m=normalize(t["outfit"],t["rig"])
            v2,c2,m2=normalize(reconstruct(t["rig"],v,c),t["rig"])
            np.testing.assert_allclose(v2,v,atol=1e-6)
            np.testing.assert_array_equal(c,c2)
            np.testing.assert_array_equal(m,m2)
            self.assertEqual(len(features(row["input"]["attributes"])),8)
            self.assertEqual(v.shape,(OUTPUT_WIDTH,))
    def test_split_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            generate(root/"batch",15,729,96,recipes_only=True)
            (root/"batch/test.jsonl").unlink()
            self.assertEqual(export_vectors(root/"batch",root/"train")["count"],9)
            self.assertEqual(export_vectors(root/"batch",root/"val","validation")["count"],3)
            with self.assertRaises(ValueError):
                export_vectors(root/"batch",root/"reserved","test")
            with (root/"batch/train.jsonl").open("ab") as f:
                f.write(b"{}\n")
            with self.assertRaises(ValueError):
                export_vectors(root/"batch",root/"bad")
            self.assertFalse((root/"bad").exists())
