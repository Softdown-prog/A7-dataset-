"""Native animation comparison and color depth regression tests."""
import copy
import json
import math
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from a7_dataset.volume_engine.volume_animation_review import compare_animations
from a7_dataset.volume_engine.volume_animation_diagnostics import (
    AnimationSample, ContactMeasurement, JointBend, diagnose_animation,
)
from a7_dataset.volume_engine.volume_color_depth import indexed256, rgb565


def fixture():
    recipe = {
        "contract": "A7_VOLUMETRIC_V1",
        "materials": {"red": [210, 60, 50], "blue": [50, 90, 220]},
        "camera": {"elevation": 35, "span": 5, "target": [0, 0, 1]},
        "parts": [
            {"id": "base", "kind": "box", "material": "red",
             "center": [0, 0, .25], "radii": [.5, .3, .25]},
            {"id": "arm", "kind": "box", "material": "blue",
             "center": [.75, 0, 1], "radii": [.6, .18, .18]},
        ],
        "rig": {
            "contract": "A7_VOLUME_RIG_V1",
            "joints": [
                {"name": "root", "pivot": [0, 0, 0], "parent": None},
                {"name": "shoulder", "pivot": [0, 0, 1], "parent": "root"},
            ],
            "bindings": {"base": "root", "arm": "shoulder"},
        },
    }
    clip = {
        "contract": "A7_VOLUME_CLIP_V1", "id": "walk", "loop": True,
        "frameCount": 4, "frameDurationMs": 120, "groundParts": ["base"],
        "keyframes": [
            {"time": 0, "rotations": {}},
            {"time": .5, "rotations": {"shoulder": [0, 0, 90]}},
            {"time": 1, "rotations": {}},
        ],
    }
    return recipe, clip



def _pose(time, x=0., z=0., limb_y=1., equipment=0., weight=1., material="leather"):
    triangles = [("sole", material, ((x, 0., z), (x + .2, 0., z), (x, .2, z)))]
    joints = {"hip": (x, 0., 0.), "knee": (x + 1., 0., 0.),
              "ankle": (x + 1., limb_y, 0.)}
    feet = {"sole": ContactMeasurement((x, 0., z), (0., 0., 0.), weight)}
    return AnimationSample(time, triangles, joints, feet, {"grip": equipment})


class VolumeAnimationReviewTests(unittest.TestCase):
    def test_diagnostics_detect_geometry_contacts_limits_and_loop(self):
        poses = [_pose(0., z=-.1), _pose(.25, .15, limb_y=1.25, equipment=.07),
                 _pose(.5, 1.1), _pose(.75, 1.5)]
        report = diagnose_animation(
            poses, rest_joints=poses[0].joints,
            segments=(("hip", "knee"), ("knee", "ankle")),
            bends=(JointBend("hip", "knee", "ankle", 10., 75.),),
            loop=True, endpoint=_pose(1., .2))
        expected = {
            "footSlip": math.hypot(1.5, .1), "footAnchorError": 1.5,
            "footTargetError": 0., "groundPenetration": .1, "limbLengthError": .25,
            "vertexStep": .95, "jointLimitError": 15., "equipmentGap": .07,
            "velocityChange": 1.9, "loopStep": math.hypot(1.5, .1),
            "loopEndpointError": math.hypot(.2, .1),
        }
        self.assertEqual(report["metrics"].keys(), expected.keys())
        for name, target in expected.items():
            with self.subTest(metric=name):
                self.assertLessEqual(abs(report["metrics"][name] - target),
                                     max(1e-12, abs(target)*1e-6))
        self.assertEqual({f["kind"] for f in report["findings"]},
                         expected.keys() - {"footTargetError"})
        self.assertTrue(any(f["kind"] == "loopStep" and f["seam"] for f in report["findings"]))
        self.assertEqual(diagnose_animation(poses, loop=True), diagnose_animation(poses, loop=True))

    def test_fixed_cycle_and_identity_regression(self):
        samples = [_pose(0.), _pose(.25, weight=.25), _pose(.5), _pose(.75)]
        report = diagnose_animation(samples, loop=True, endpoint=_pose(1.))
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["fullSupportSamples"], 3)
        self.assertEqual(report["metrics"]["loopEndpointError"], 0.)
        self.assertTrue(all(value == 0 for value in report["metrics"].values()))
        changed = [samples[0], _pose(.5, material="steel")]
        self.assertEqual([f["kind"] for f in diagnose_animation(changed)["findings"]],
                         ["meshIdentity"])

    def test_real_comparison_board_and_report(self):
        recipe, before = fixture()
        after = copy.deepcopy(before)
        after["keyframes"][1]["rotations"]["shoulder"] = [0, 0, 45]
        original = copy.deepcopy((recipe, before, after))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "review"
            report = compare_animations(recipe, [before], recipe, [after], root, 48)
            self.assertEqual(json.loads((root / "metrics.json").read_text()), report)
            self.assertFalse(report["artApproved"])
            self.assertFalse(report["runtimePromotion"])
            self.assertTrue(report["partMaterialTopologyPreserved"])
            folder = root / "walk"
            with Image.open(folder / "comparison.png") as board:
                self.assertEqual((board.mode, board.size), ("RGB", (84 + 48*4, 22 + 48*8)))
            for label in ("before", "after"):
                metrics = report["clips"]["walk"][label]
                self.assertEqual(metrics["sampleCount"], 4)
                self.assertIsNone(metrics["metrics"]["footTargetError"])
                self.assertEqual(metrics["metrics"]["loopEndpointError"], 0.)
                self.assertEqual(metrics["rgbaBytes"], (folder / label / "spritesheet.png").stat().st_size)
                self.assertEqual(metrics["rgb565Bytes"], (folder / label / "rgb565.png").stat().st_size)
                self.assertEqual(metrics["rgbaWithinDefaultBudget"], metrics["rgbaBytes"] <= 1000000)
                self.assertEqual(metrics["withinDefaultBudget"], metrics["rgb565Bytes"] <= 1000000)
                with Image.open(folder / label / "spritesheet.png") as atlas, Image.open(folder / label / "rgb565.png") as reduced:
                    self.assertEqual(rgb565(atlas).tobytes(), reduced.tobytes())
            self.assertNotEqual((folder / "before" / "spritesheet.png").read_bytes(),
                                (folder / "after" / "spritesheet.png").read_bytes())
            with self.assertRaisesRegex(ValueError, "empty output"):
                compare_animations(recipe, [before], recipe, [after], root, 48)
        self.assertEqual((recipe, before, after), original)

    def test_mismatched_timeline_and_invalid_rig_rejected_before_export(self):
        recipe, clip = fixture()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "new"
            after = dict(clip, frameDurationMs=100)
            with self.assertRaisesRegex(ValueError, "matching timelines"):
                compare_animations(recipe, [clip], recipe, [after], root, 32)
            bad = {k: v for k, v in recipe.items() if k != "rig"}
            with self.assertRaisesRegex(ValueError, "explicit rigs"):
                compare_animations(recipe, [clip], bad, [clip], root, 32)
            self.assertFalse(root.exists())

    def test_rgb565_levels_and_alpha(self):
        image = Image.new("RGBA", (256, 1))
        image.putdata([(i, i, i, i) for i in range(256)])
        converted = rgb565(image)
        self.assertEqual(converted.mode, "RGBA")
        self.assertEqual(converted.getchannel("A").tobytes(), image.getchannel("A").tobytes())
        self.assertEqual([len(set(converted.getchannel(c).getdata())) for c in "RGB"], [32,64,32])
        self.assertEqual(rgb565(converted).tobytes(), converted.tobytes())
        self.assertLessEqual(max(abs(a-b) for p,q in zip(image.getdata(), converted.getdata())
                                 for a,b in zip(p,q)), 4)
        with self.assertRaises(ValueError):
            indexed256(image)

    def test_indexed_png_roundtrip(self):
        image = Image.new("RGBA", (256, 2))
        image.putdata([(i, (i*17)%256, (i*31)%256, 255) for i in range(256)]*2)
        image.putpixel((0,0), (0,0,0,0))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "palette.png"
            indexed256(image).save(path)
            with Image.open(path) as result:
                self.assertEqual(result.mode, "P")
                self.assertEqual(result.info["transparency"], 255)
                self.assertEqual(result.convert("RGBA").getchannel("A").tobytes(),
                                 image.getchannel("A").tobytes())
                self.assertLessEqual(len(set(result.getdata())), 256)


if __name__ == "__main__":
    unittest.main()
