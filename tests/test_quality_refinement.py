import tempfile
import unittest
from pathlib import Path
import numpy as np
from a7_dataset import organic_batch, organic_audit, organic_in_domain, quality_review
from a7_dataset.organic_finish import local_normals, contact_factor

class QualityRefinementTests(unittest.TestCase):
    def test_legacy_rasters(self):
        self.assertEqual(len(quality_review.regression()),6)
    def test_versioned_candidates(self):
        for v1,v2 in (("wood-v1","wood-v2"),("foliage-v1","foliage-v2")):
            old,new=organic_batch.PROFILES[v1],organic_batch.PROFILES[v2]
            self.assertEqual(old.FAMILIES,new.FAMILIES)
            for family in new.FAMILIES:
                for size in (64,96,256):
                    r=new.recipe_for(family,729,size)
                    base=old.render(old.recipe_for(family,729,size))
                    a=new.render(r)
                    self.assertFalse(np.array_equal(base["image"],a["image"]))
                    mask=a["mask"]>0
                    np.testing.assert_array_equal(mask,a["image"][...,3]>0)
                    np.testing.assert_array_equal(mask,a["materials"]>0)
                    self.assertFalse(mask[[0,-1],:].any())
                    self.assertFalse(mask[:,[0,-1]].any())
                    self.assertTrue((a["depth"][~mask]==0).all())
                    np.testing.assert_array_equal(a["image"],new.render(r)["image"])
            with tempfile.TemporaryDirectory() as tmp:
                out=Path(tmp)/"batch"
                organic_batch.generate(out,4,729,64,profile=v2)
                self.assertEqual(organic_audit.audit([out])["count"],4)
                with self.assertRaisesRegex(ValueError,"correlated"):
                    organic_in_domain.config([v1,v2],[1],[2],1,64)
    def test_local_normals(self):
        h=np.zeros((8,8)); p=np.zeros((8,8),dtype=np.uint8)
        h[:,2:4]=.1; p[:,2:4]=1
        h[:,4:6]=.8; p[:,4:6]=2
        n=local_normals(h,p,.25)
        np.testing.assert_allclose(n[p>0],np.tile([0,0,1],(32,1)))
        shade=contact_factor(h,p,1)
        self.assertLess(shade[3,3],1)
        self.assertEqual(shade[3,4],1)
