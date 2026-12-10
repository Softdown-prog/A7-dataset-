import json
import tempfile
import unittest
from pathlib import Path
import numpy as np
from a7_dataset import organic_wood as wood, organic_batch
from a7_dataset.batch import digest

class WoodTests(unittest.TestCase):
    def test_fields_and_recolor(self):
        for f in wood.FAMILIES:
            for size in (64,96,256):
                for seed in (729,8101):
                    r=wood.recipe_for(f,seed,size)
                    a=wood.render(r)
                    b=wood.render({**r,"bark":[50,70,90],"cut":[230,170,90]})
                    mask=a["mask"]>0
                    self.assertTrue(mask.any())
                    self.assertFalse(mask[[0,-1],:].any())
                    self.assertFalse(mask[:,[0,-1]].any())
                    np.testing.assert_array_equal(a["image"][...,3]>0,mask)
                    np.testing.assert_array_equal(a["materials"]>0,mask)
                    for k in ("mask","depth","normal","materials"):
                        np.testing.assert_array_equal(a[k],b[k])
                    self.assertFalse(np.array_equal(a["image"],b["image"]))
                    self.assertEqual(a["depth"].dtype,np.uint16)
                    self.assertTrue((a["depth"][~mask]==0).all())
                    if f in ("stump_radial","log_cut"):
                        self.assertTrue((a["materials"]==2).any())
                    else:
                        self.assertFalse((a["materials"]==2).any())
                    np.testing.assert_array_equal(a["image"],wood.render(r)["image"])
    def test_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"wood"
            report=organic_batch.generate(out,8,729,96,review=True,profile="wood-v1")
            self.assertEqual(report["schema"],"A7_ORGANIC_WOOD_BATCH_V1")
            self.assertEqual(report["material_labels"],{"background":0,"bark":1,"cut":2})
            for s in ("train","validation","test"):
                raw=(out/(s+".jsonl")).read_bytes()
                self.assertEqual(digest(raw),report["splits"][s]["sha256"])
                for line in raw.splitlines():
                    row=json.loads(line)
                    self.assertEqual(wood.FAMILIES[row["input"]["family"]],s)
                    self.assertFalse(row["training_approved"])
                    for asset in row["assets"].values():
                        self.assertEqual(digest((out/asset["path"]).read_bytes()),asset["sha256"])
            self.assertEqual(report["review"]["count"],4)
            with self.assertRaises(FileExistsError):
                organic_batch.generate(out,8,729,profile="wood-v1")
    def test_bad_recipe(self):
        r=wood.recipe_for("stump_radial",729)
        for bad in ({"seed":True},{"branches":0},{"detail":float("nan")},{"path":"x"},{"light":[0,0,-1]}):
            with self.assertRaises(ValueError):
                wood.render({**r,**bad})
