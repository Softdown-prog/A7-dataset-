import tempfile
import unittest
from pathlib import Path
from io import BytesIO
import numpy as np
from PIL import Image
from a7_dataset import edge_coverage_review as edge
from a7_dataset.batch import digest

class CoverageTests(unittest.TestCase):
    def test_premultiplied_and_core(self):
        native=np.zeros((2,2,4),dtype=np.uint8)
        native[0,0]=[200,50,30,255]
        high=np.zeros((4,4,4),dtype=np.uint8)
        high[:2,:2]=[1,2,3,255]
        high[2,2]=[255,0,0,255]
        high[2,3]=[0,255,0,255]
        # Transparent RGB must not contaminate the average.
        high[3,2,:3]=[255,255,255]
        out,coverage=edge.edge_only(native,high,2)
        np.testing.assert_array_equal(out[0,0],native[0,0])
        np.testing.assert_array_equal(out[1,1],[188,188,0,128])
        self.assertEqual(coverage[1,1],128)
        self.assertTrue((out[0,1]==0).all())

    def test_real_render_and_native_maps(self):
        for size,factor in ((64,4),(96,2)):
            for label,r in edge.cases(729,size,factor):
                native,image,coverage,maps=edge.render(r)
                core=(native[...,3]==255)&(coverage==255)
                np.testing.assert_array_equal(image[core],native[core])
                np.testing.assert_array_equal(image[...,3],coverage)
                self.assertTrue(((coverage>0)&(coverage<255)).any(),label)
                with Image.open(BytesIO(maps["mask"])) as im:
                    np.testing.assert_array_equal(np.asarray(im),native[...,3])
                np.testing.assert_array_equal(image,edge.render(r)[1])

    def test_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"review"
            r=edge.review(out)
            self.assertEqual(len(r["records"]),13)
            self.assertFalse(r["training_approved"])
            self.assertFalse(r["test_accessed"])
            self.assertEqual(digest((out/"pairs.png").read_bytes()),r["pairs_sha256"])
            for row in r["records"]:
                self.assertGreater(row["partial_alpha_pixels"],0)
                self.assertGreater(row["unchanged_core_pixels"],0)
                for a in row["assets"].values():
                    self.assertEqual(digest((out/a["path"]).read_bytes()),a["sha256"])
    def test_limits(self):
        _,r=next(edge.cases(729,96,2))
        for bad in ({**r,"factor":4},{**r,"factor":True},{**r,"source":"anatomy"}):
            with self.assertRaises(ValueError):
                edge.validate(bad)
