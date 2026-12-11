"""Original Wizard V03 walk pilot, adapted to native unittest and declarative rig."""
import json
import math
from pathlib import Path
import unittest

from a7_dataset.volume_engine.volume_animation import clip_samples, validate_clip
from a7_dataset.volume_engine.volume_rig_spec import compile_rig
from a7_dataset.volume_engine.volumetric import mesh

ROOT = Path(__file__).resolve().parents[1] / "examples" / "volume_engine" / "wizard"


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


class WizardWalkIKTests(unittest.TestCase):
    def test_wizard_walk_contact_and_loop(self):
        recipe = read("wizard_v03.rigged.recipe.json")
        clip = read("wizard_v03.walk.json")
        triangles = mesh(recipe)
        rig = compile_rig(recipe["rig"], {name for name, _, _ in triangles})
        validate_clip(clip, rig)
        samples = list(clip_samples(triangles, rig, clip, include_endpoint=True))
        self.assertEqual(len(samples), 9)
        self.assertEqual(clip["frameCount"], 8)
        self.assertTrue(clip["loop"])
        self.assertEqual(clip["footIK"]["cycleTravel"], [0, -.24, 0])
        self.assertEqual(len(recipe["parts"]), 72)
        loop = max(math.dist(samples[0].joints[j], samples[-1].joints[j])
                   for j in rig.joints)
        self.assertLess(loop, 1e-7)
        self.assertTrue(any(s.triangles != samples[0].triangles for s in samples[1:-1]))
        grip = max(s.equipment_contacts["staff_grip"] for s in samples)
        self.assertLess(grip, 1e-6)
        residuals, stance, staff_ground, ground_penetration = [], {}, [], []
        staff_motion = 0.
        for sample in samples:
            self.assertTrue(sample.foot_contacts)
            for part, weight in sample.foot_contacts.items():
                if weight >= .999999:
                    residuals.append(sample.foot_residuals[part])
                    stance.setdefault(part, []).append(sample.time)
            for chain in rig.ik_chains.values():
                for a, b in zip(chain.joints, chain.joints[1:]):
                    self.assertAlmostEqual(math.dist(sample.joints[a], sample.joints[b]),
                                           math.dist(rig.joints[a].pivot, rig.joints[b].pivot),
                                           delta=1e-8)
            for a, b in zip(samples[0].triangles, sample.triangles, strict=True):
                if a[0].startswith("staff_"):
                    self.assertEqual(a[0], b[0])
                    for i in range(3):
                        self.assertAlmostEqual(math.dist(a[2][i], a[2][(i+1)%3]),
                                               math.dist(b[2][i], b[2][(i+1)%3]),
                                               delta=1e-8)
                    staff_motion = max(staff_motion, *(math.dist(x, y)
                                       for x, y in zip(a[2], b[2], strict=True)))
            staff_ground.append(min(v[2] for part, _, vs in sample.triangles
                                    if part.startswith("staff_") for v in vs))
            ground_penetration.append(max(0., -min(v[2] for part, _, vs in sample.triangles
                                      if part in clip["groundParts"] for v in vs)))
        self.assertEqual(set(stance), {"boot_l", "boot_r"})
        self.assertTrue(all(len(times) >= 3 for times in stance.values()))
        self.assertTrue(all(math.isfinite(v)
                            for v in residuals + staff_ground + ground_penetration))
        self.assertGreater(staff_motion, .01)
        # Original diagnostics, not automatic art approval.
        print("A7_WIZARD_WALK_METRICS " + json.dumps({
            "frames": 8, "loopError": loop, "maxGripError": grip,
            "maxFullContactResidual": max(residuals),
            "maxFootPenetration": max(ground_penetration),
            "minStaffHeight": min(staff_ground), "maxStaffMotion": staff_motion,
            "stanceSamples": stance, "cycleTravel": clip["footIK"]["cycleTravel"],
        }), flush=True)


if __name__ == "__main__":
    unittest.main()
