import json
import tempfile
import unittest
from pathlib import Path
import numpy as np
from a7_dataset import organic,organic_batch,panel
from a7_dataset.batch import digest

class OrganicTests(unittest.TestCase):
    def test_maps_geometry_and_materials(self):
        for family in organic.FAMILIES:
            for size in (64,96,256):
                for seed in (729,8101):
                    r=organic.recipe_for(family,seed,size)
                    a=organic.render(r)
                    b=organic.render(r)
                    for key in a:
                        np.testing.assert_array_equal(a[key],b[key])
                    m=a["mask"]>0
                    self.assertTrue(m.any())
                    self.assertFalse(m[[0,-1],:].any())
                    self.assertFalse(m[:,[0,-1]].any())
                    np.testing.assert_array_equal(a["image"][:,:,3]>0,m)
                    np.testing.assert_array_equal(a["materials"]>0,m)
                    np.testing.assert_array_equal(a["normal"][:,:,3]>0,m)
                    self.assertTrue((a["image"][~m]==0).all())
                    self.assertTrue((a["depth"][~m]==0).all())
                    self.assertEqual(a["depth"].dtype,np.uint16)
                    self.assertGreater(a["depth"].max(),0)
                    # Albedo/material change must not alter geometry.
                    changed=organic.render({**r,"color":[230,20,70],"accent":[80,110,190],"accent_coverage":0.})
                    for key in ("mask","depth","normal"):
                        np.testing.assert_array_equal(a[key],changed[key])
                    self.assertFalse((changed["materials"]==2).any())
                    self.assertFalse(np.array_equal(a["image"],changed["image"]))

    def test_batch_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            report=organic_batch.generate(root/"batch",8,729,96,review=True)
            self.assertEqual([report["splits"][s]["count"] for s in ("train","validation","test")],[4,2,2])
            for split in report["splits"]:
                raw=(root/"batch"/(split+".jsonl")).read_bytes()
                self.assertEqual(digest(raw),report["splits"][split]["sha256"])
                for line in raw.splitlines():
                    row=json.loads(line)
                    self.assertEqual(organic.FAMILIES[row["input"]["family"]],split)
                    self.assertFalse(row["training_approved"])
                    for a in row["assets"].values():
                        self.assertEqual(digest((root/"batch"/a["path"]).read_bytes()),a["sha256"])
            self.assertEqual(report["review"]["split"],"train")
            self.assertEqual(report["review"]["count"],4)
            with self.assertRaises(FileExistsError):
                organic_batch.generate(root/"batch",8,729)

    def test_strict_preview(self):
        r=organic.recipe_for("rock_round",729)
        result=panel.preview({"recipe":r})
        self.assertIsNone(result["commands"])
        self.assertIn("materials",result["maps"])
        self.assertFalse(result["art_approved"])
        for bad in ({**r,"phase":float("nan")},{**r,"size":True},{**r,"path":"x"},
                    {**r,"light":[0,0,-1]},{**r,"family":"unknown"}):
            with self.assertRaises(ValueError):
                organic.render(bad)
