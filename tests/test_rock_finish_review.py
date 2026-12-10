import tempfile
import unittest
from pathlib import Path
import numpy as np
from a7_dataset import rock_finish_review as finish, organic_rock as old
from a7_dataset.batch import digest

class RockFinishTests(unittest.TestCase):
    def test_maps_and_recolor(self):
        for size in (64,96,256):
            for family in finish.FAMILIES:
                r=finish.recipe_for(family,729,size)
                a=finish.render(r); b=old.render(r["base"])
                mask=a["mask"]>0
                np.testing.assert_array_equal(a["mask"],b["mask"])
                np.testing.assert_array_equal(a["image"][...,3]>0,mask)
                np.testing.assert_array_equal(a["normal"][...,3]>0,mask)
                self.assertFalse(np.array_equal(a["depth"],b["depth"]))
                self.assertFalse(np.array_equal(a["image"],b["image"]))
                self.assertEqual(a["depth"].dtype,np.uint16)
                for k in ("depth","blend","materials","albedo"):
                    self.assertTrue((a[k][~mask]==0).all())
                recolor=finish.render({**r,"base":{**r["base"],"stone":[20,80,100],"moss":[220,100,10]}})
                for k in ("mask","depth","normal","materials","blend"):
                    np.testing.assert_array_equal(a[k],recolor[k])
                np.testing.assert_array_equal(a["image"],finish.render(r)["image"])
                for coverage in (0,1):
                    edge=finish.render({**r,"base":{**r["base"],"moss_coverage":coverage}})
                    self.assertTrue((edge["blend"][mask]==255*coverage).all())
                    self.assertTrue((edge["materials"][mask]==1+coverage).all())

    def test_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"review"
            report=finish.review(p)
            self.assertEqual(len(report["records"]),6)
            self.assertEqual(len(report["baseline_verified"]),2)
            self.assertFalse(report["training_approved"])
            self.assertFalse(report["test_accessed"])
            self.assertEqual(digest((p/"pairs.png").read_bytes()),report["pairs_sha256"])
            for row in report["records"]:
                self.assertTrue(row["alpha_equal"])
                for asset in row["assets"].values():
                    self.assertEqual(digest((p/asset["path"]).read_bytes()),asset["sha256"])
    def test_reserved(self):
        for f in ("stratified_rock","fractured_mass"):
            with self.assertRaises(ValueError):
                finish.recipe_for(f,729)
    def test_cavity_excludes_background(self):
        mask=np.zeros((8,8),dtype=bool); mask[2:6,2:6]=True
        height=mask.astype(float)*.5
        self.assertTrue((finish.cavity(height,mask)==0).all())
        height[3,3]=.2
        self.assertGreater(finish.cavity(height,mask)[3,3],0)
