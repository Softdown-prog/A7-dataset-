import tempfile
import unittest
from pathlib import Path
import numpy as np
from a7_dataset import organic_rock as rock, organic_batch, organic_audit

class RockTests(unittest.TestCase):
    def test_maps_and_material_transition(self):
        for family in rock.FAMILIES:
            for size in (64,96,256):
                r=rock.recipe_for(family,729,size)
                a=rock.render(r)
                m=a["mask"]>0
                np.testing.assert_array_equal(m,a["image"][...,3]>0)
                np.testing.assert_array_equal(m,a["materials"]>0)
                self.assertFalse(m[[0,-1],:].any())
                self.assertFalse(m[:,[0,-1]].any())
                self.assertEqual(a["depth"].dtype,np.uint16)
                self.assertTrue((a["blend"][~m]==0).all())
                self.assertTrue(((a["blend"]>0)&(a["blend"]<255)&m).any())
                recolor=rock.render({**r,"stone":[10,90,130],"moss":[200,120,30]})
                for k in ("depth","normal","mask","materials","blend"):
                    np.testing.assert_array_equal(a[k],recolor[k])
                self.assertFalse(np.array_equal(a["image"],recolor["image"]))
                np.testing.assert_array_equal(a["image"],rock.render(r)["image"])
                bare=rock.render({**r,"moss_coverage":0})
                full=rock.render({**r,"moss_coverage":1})
                np.testing.assert_array_equal(bare["mask"],full["mask"])
                self.assertTrue((bare["blend"]==0).all())
                self.assertTrue((full["blend"][m]==255).all())
                self.assertTrue((bare["materials"][m]==1).all())
                self.assertTrue((full["materials"][m]==2).all())
    def test_audit_and_split(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"rocks"
            report=organic_batch.generate(p,8,729,96,review=True,profile="rock-v1")
            self.assertEqual(report["schema"],"A7_ORGANIC_ROCK_BATCH_V1")
            self.assertEqual(report["review"]["count"],4)
            result=organic_audit.audit([p])
            self.assertEqual(result["count"],8)
            self.assertEqual(result["splits"],{"train":4,"validation":2,"test":2})
            self.assertFalse(result["training_approved"])
    def test_bad_recipe(self):
        r=rock.recipe_for("weathered_oval",729)
        for bad in ({"seed":True},{"moss_coverage":1.1},{"edge_softness":0},
                    {"roughness":float("nan")},{"path":"x"},{"light":[0,0,-1]}):
            with self.assertRaises(ValueError):
                rock.render({**r,**bad})
