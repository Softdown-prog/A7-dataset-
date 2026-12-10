import tempfile
import unittest
from pathlib import Path
import numpy as np
from a7_dataset import organic_foliage as foliage, organic_batch, organic_audit

class FoliageTests(unittest.TestCase):
    def test_hierarchy_and_maps(self):
        for family in foliage.FAMILIES:
            for size in (64,96,256):
                for seed in (729,8101):
                    r=foliage.recipe_for(family,seed,size)
                    nodes=foliage.hierarchy(r)
                    self.assertEqual(len(nodes),1+r["branches"]*(1+r["leaves_per_branch"]))
                    byid={node["id"]:node for node in nodes}
                    for node in nodes[1:]:
                        self.assertLess(node["parent"],node["id"])
                        if node["kind"]=="leaf":
                            self.assertEqual(byid[node["parent"]]["kind"],"stem")
                    a=foliage.render(r)
                    b=foliage.render({**r,"leaf":[220,70,50],"stem":[80,90,110],"vein":[250,200,100]})
                    m=a["mask"]>0
                    self.assertTrue(m.any())
                    self.assertFalse(m[[0,-1],:].any())
                    self.assertFalse(m[:,[0,-1]].any())
                    np.testing.assert_array_equal(m,a["image"][...,3]>0)
                    np.testing.assert_array_equal(m,a["materials"]>0)
                    np.testing.assert_array_equal(m,a["parts"]>0)
                    self.assertTrue(set(np.unique(a["parts"]))<=set(byid))
                    self.assertTrue((a["materials"]==2).any())
                    for k in ("mask","depth","normal","materials","parts"):
                        np.testing.assert_array_equal(a[k],b[k])
                    self.assertFalse(np.array_equal(a["image"],b["image"]))
                    np.testing.assert_array_equal(a["image"],foliage.render(r)["image"])
    def test_profiles_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for profile in ("surface-v1","wood-v1","foliage-v1"):
                report=organic_batch.generate(root/profile,8,729,64,profile=profile,review=True)
                self.assertEqual(report["review"]["count"],4)
            result=organic_audit.audit([root/p for p in ("surface-v1","wood-v1","foliage-v1")])
            self.assertEqual(result["count"],24)
            self.assertFalse(result["training_approved"])
            with self.assertRaisesRegex(ValueError,"duplicate"):
                organic_audit.audit([root/"foliage-v1"]*2)
    def test_invalid(self):
        r=foliage.recipe_for("rounded_shrub",729)
        for change in ({"branches":0},{"seed":True},{"spread":float("nan")},{"path":"x"},{"light":[0,0,-1]}):
            with self.assertRaises(ValueError):
                foliage.render({**r,**change})
