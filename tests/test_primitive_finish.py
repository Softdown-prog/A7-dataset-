import tempfile
import unittest
from pathlib import Path
import numpy as np
from a7_dataset import primitive_finish as finish
from a7_dataset.render import render
from a7_dataset.batch import digest

class FinishTests(unittest.TestCase):
    def test_preserves_support_and_is_deterministic(self):
        for size in (64,96,256):
            for label,r in finish.cases(729,size):
                old=render(r["base"])[1]
                new,albedo=finish.render(r)
                np.testing.assert_array_equal(old[...,3],new[...,3])
                np.testing.assert_array_equal(new,finish.render(r)[0])
                mask=new[...,3]>0
                self.assertTrue(mask.any())
                self.assertTrue((new[~mask]==0).all())
                self.assertTrue((albedo[~mask]==0).all())
                self.assertFalse(np.array_equal(old,new),label)
    def test_paired_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"review"
            r=finish.review(out)
            self.assertEqual(len(r["records"]),11)
            self.assertEqual(len(r["baseline_verified"]),11)
            self.assertFalse(r["art_approved"])
            self.assertFalse(r["test_accessed"])
            self.assertEqual(digest((out/"pairs.png").read_bytes()),r["pairs_sha256"])
            for row in r["records"]:
                self.assertTrue(row["alpha_equal"])
                for a in row["assets"].values():
                    self.assertEqual(digest((out/a["path"]).read_bytes()),a["sha256"])
    def test_reject_heldout_and_invalid(self):
        _,r=next(finish.cases(729,96))
        for b in ({**r["base"],"formula":"ring"},{**r["base"],"formula":"cone"},
                  {**r["base"],"rx":float("nan")},{**r["base"],"light":[0,0,-1]}):
            with self.assertRaises(ValueError):
                finish.render({**r,"base":b})
