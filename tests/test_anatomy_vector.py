import unittest
import numpy as np
from a7_dataset.anatomy import FAMILIES,generate_recipe
from a7_dataset.anatomy_rig import extract_rig
from a7_dataset.anatomy_vector import normalize,reconstruct,compare_rigs,features

class AnatomyVectorTests(unittest.TestCase):
    def test_roundtrip(self):
        for family in FAMILIES:
            rig=extract_rig(generate_recipe(family,729,96))
            values=normalize(rig)
            self.assertEqual(values.shape,(16,8))
            attrs=rig["condition"]
            recovered=reconstruct(attrs,values)
            for value in compare_rigs(recovered,rig).values():
                self.assertLess(value,1e-9)
            self.assertEqual(len(features(attrs)),5)
            bad=values.copy()
            bad[0,2]=.1
            with self.assertRaises(ValueError):
                reconstruct(attrs,bad)
            bad=values.copy()
            bad[1,0]=float("nan")
            with self.assertRaises(ValueError):
                reconstruct(attrs,bad)
