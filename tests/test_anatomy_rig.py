import math
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
import numpy as np
from a7_dataset.anatomy import FAMILIES,generate_recipe
from a7_dataset.anatomy_batch import generate
from a7_dataset.anatomy_rig import extract_rig,forward_kinematics,wrap
from a7_dataset.anatomy_rig_export import export_rigs

class RigTests(unittest.TestCase):
    def test_rest_and_rotation(self):
        for family in FAMILIES:
            recipe=generate_recipe(family,729,96)
            rig=extract_rig(recipe)
            rest=forward_kinematics(rig)
            pose=forward_kinematics(rig,{"left_upper_arm":.25,"right_thigh":-.2})
            for part in recipe["parts"]:
                role,parent=part["id"],part["parent"]
                p=part["primitive"]
                np.testing.assert_allclose(rest[role]["center"],p["center"],atol=1e-12)
                self.assertAlmostEqual(wrap(rest[role]["angle"]-p["angle"]),0.)
                if parent:
                    np.testing.assert_allclose(rest[role]["pivot"],part["anchor"],atol=1e-12)
                    self.assertAlmostEqual(math.dist(rest[role]["pivot"],rest[parent]["pivot"]),
                                           math.dist(pose[role]["pivot"],pose[parent]["pivot"]))
            self.assertNotEqual(rest["left_hand"]["pivot"],pose["left_hand"]["pivot"])
            self.assertEqual(rest["head"],pose["head"])
            bad=deepcopy(rig)
            bad["bones"][1]["parent"]="head"
            with self.assertRaises(ValueError):
                forward_kinematics(bad)
    def test_split_isolation_and_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            batch=root/"batch"
            generate(batch,5,729,96)
            (batch/"test.jsonl").unlink()
            (batch/"validation.jsonl").unlink()
            report=export_rigs(batch,root/"rigs",verify_assets=True)
            self.assertEqual(report["count"],3)
            with self.assertRaises(ValueError):
                export_rigs(batch,root/"test","test")
            with (batch/"train.jsonl").open("ab") as stream:
                stream.write(b"{}\n")
            with self.assertRaises(ValueError):
                export_rigs(batch,root/"bad")
            self.assertFalse((root/"bad").exists())
