import tempfile
import unittest
from pathlib import Path
import numpy as np
from a7_dataset import object_finish as finish
from a7_dataset.composition import assemble, object_recipe
from a7_dataset.batch import digest

class ObjectFinishTests(unittest.TestCase):
    def test_geometry_and_replay(self):
        for label,r in finish.cases(729,96):
            old=assemble(r["base"],shaded=True)[4]
            new,albedo=finish.render(r)
            np.testing.assert_array_equal(old[...,3],new[...,3])
            np.testing.assert_array_equal(new,finish.render(r)[0])
            self.assertTrue((albedo[new[...,3]==0]==0).all())
            self.assertFalse(np.array_equal(old,new),label)
    def test_contact_no_wrap(self):
        labels=np.zeros((8,8),dtype=np.uint8)
        labels[0,0]=2
        field=finish.contact(labels,1)
        self.assertEqual(field[0,1],1)
        self.assertEqual(field[-1,-1],0)
    def test_heldout_rejected(self):
        for family in ("chest","tower"):
            with self.assertRaises(ValueError):
                finish.finish_recipe(object_recipe(family,729,96),729)
    def test_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"review"
            r=finish.review(out)
            self.assertEqual(len(r["records"]),12)
            self.assertEqual(len(r["baseline_verified"]),12)
            self.assertFalse(r["test_accessed"])
            self.assertFalse(r["art_approved"])
            self.assertEqual(digest((out/"pairs.png").read_bytes()),r["pairs_sha256"])
            for row in r["records"]:
                self.assertTrue(row["alpha_equal"])
                self.assertIn("parts",row["assets"])
                for a in row["assets"].values():
                    self.assertEqual(digest((out/a["path"]).read_bytes()),a["sha256"])
