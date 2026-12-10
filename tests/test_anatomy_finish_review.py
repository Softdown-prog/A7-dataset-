import tempfile
import unittest
from pathlib import Path
import numpy as np
from a7_dataset import anatomy_finish_review as finish, anatomy
from a7_dataset.anatomy_rig import extract_rig
from a7_dataset.batch import digest

class AnatomyFinishTests(unittest.TestCase):
    def test_topology_and_maps(self):
        for size in (64,96,256):
            for family in finish.FAMILIES:
                r=finish.recipe_for(family,729,size)
                base,candidate=finish.resolve(r)
                a=extract_rig(base); b=extract_rig(candidate)
                for x,y in zip(a["bones"],b["bones"]):
                    for key in ("id","parent","joint_offset","center_offset","rotation","depth"):
                        self.assertEqual(x[key],y[key])
                result=finish.render(r)
                _,mask,_,labels,_=anatomy.assemble(candidate)
                np.testing.assert_array_equal(mask,result["image"][...,3]>0)
                np.testing.assert_array_equal(mask,result["mask"]>0)
                np.testing.assert_array_equal(labels,result["parts"])
                self.assertEqual(len(candidate["joints"]),15)
                self.assertEqual(set(np.unique(labels)),set(range(17)))
                self.assertTrue((result["albedo"][~mask]==0).all())
                self.assertTrue((result["depth"][~mask]==0).all())
                np.testing.assert_array_equal(result["image"],finish.render(r)["image"])
                self.assertFalse(np.array_equal(result["image"],anatomy.assemble(base,shaded=True)[4]))
    def test_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"review"
            report=finish.review(out)
            self.assertEqual(len(report["records"]),9)
            self.assertEqual(len(report["baseline_verified"]),3)
            self.assertFalse(report["test_accessed"])
            self.assertFalse(report["training_approved"])
            self.assertEqual(digest((out/"pairs.png").read_bytes()),report["pairs_sha256"])
            for row in report["records"]:
                self.assertEqual(row["joint_count"],15)
                self.assertTrue(all(p["pixels"]>0 for p in row["visible_parts"]))
                for asset in row["assets"].values():
                    self.assertEqual(digest((out/asset["path"]).read_bytes()),asset["sha256"])
    def test_reserved(self):
        for family in ("compact","long_limbed","unknown"):
            with self.assertRaises(ValueError):
                finish.recipe_for(family,729)
