import tempfile
import unittest
from pathlib import Path
from io import BytesIO
import numpy as np
from PIL import Image
from a7_dataset import object_structure_review as structure
from a7_dataset.composition import assemble
from a7_dataset.maps import supervision_maps
from a7_dataset.object_finish import finish_recipe, render as finish_render
from a7_dataset.batch import digest

class StructureTests(unittest.TestCase):
    def test_geometry_and_supervision(self):
        for size in (64,96,256):
            for seed in (729,730,731):
                for family in structure.FAMILIES:
                    r=structure.recipe_for(family,seed,size)
                    local,base,new=structure.resolve(r)
                    self.assertGreater(len(new["parts"]),len(base["parts"]))
                    old=finish_render(finish_recipe(base,local))[0]
                    a=structure.render(r)
                    b=structure.render(r)
                    _,mask,_,labels,_=assemble(new)
                    self.assertFalse(np.array_equal(old[...,3],a["image"][...,3]))
                    np.testing.assert_array_equal(a["image"],b["image"])
                    np.testing.assert_array_equal(a["image"][...,3]>0,mask)
                    self.assertTrue((a["albedo"][~mask]==0).all())
                    self.assertEqual(set(np.unique(labels)),set(range(len(new["parts"])+1)))
                    maps=supervision_maps(new)
                    with Image.open(BytesIO(maps["parts"])) as im:
                        np.testing.assert_array_equal(np.asarray(im),labels)
                    with Image.open(BytesIO(maps["mask"])) as im:
                        np.testing.assert_array_equal(np.asarray(im)>0,mask)
    def test_review_and_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"review"
            report=structure.review(out)
            self.assertEqual(len(report["records"]),6)
            self.assertFalse(report["test_accessed"])
            self.assertFalse(report["art_approved"])
            self.assertEqual(digest((out/"pairs.png").read_bytes()),report["pairs_sha256"])
            for row in report["records"]:
                self.assertLess(row["support_iou"],1)
                self.assertTrue(all(p["pixels"]>0 for p in row["visible_parts"]))
                self.assertEqual(row["geometry_maps"],"candidate_recomputed")
                for a in row["assets"].values():
                    self.assertEqual(digest((out/a["path"]).read_bytes()),a["sha256"])
            with self.assertRaises(FileExistsError):
                structure.review(out)
    def test_reserved(self):
        for family in ("chest","tower","sword","shield"):
            with self.assertRaises(ValueError):
                structure.recipe_for(family,729)
