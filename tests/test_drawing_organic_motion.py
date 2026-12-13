"""Regression of optional analytic advection, not a fluid simulation."""
import base64
from copy import deepcopy
from io import BytesIO
import unittest

import numpy as np
from PIL import Image

from a7_dataset import drawing_effect_animation as temporal
from a7_dataset.effect_quality import Quality


class OrganicMotionTests(unittest.TestCase):
    def test_presets_real_frames(self):
        for family in ("fire", "smoke"):
            with self.subTest(family=family):
                clip=temporal.organic_example(family)
                original=deepcopy(clip)
                timeline=temporal.validate_timeline(clip)
                self.assertTrue(timeline["endpoint_scene_equal"])
                self.assertTrue(timeline["topology_stable"])
                quality=Quality(True)
                for i in range(clip["frame_count"]):
                    frame=temporal.preview({"clip":clip,"frame":i})
                    with Image.open(BytesIO(base64.b64decode(frame["image"]["png_base64"]))) as im:
                        self.assertEqual((im.mode,im.size),("RGBA",(96,96)))
                        quality.add(np.array(im))
                report=quality.report()
                self.assertEqual(report["unique_visual_frames"],24)
                self.assertFalse(report["blank_frames"])
                self.assertFalse(report["edge_contact_frames"])
                self.assertLessEqual(report["loop_seam_delta"],report["max_adjacent_delta"])
                self.assertEqual(clip,original)
                self.assertEqual(temporal.preview({"clip":clip,"frame":7}),
                                 temporal.preview({"clip":clip,"frame":7}))

    def test_recycle_and_anchor(self):
        fire=temporal.organic_example("fire")
        a,_=temporal.scene_at(fire,0)
        b,_=temporal.scene_at(fire,.25)
        self.assertEqual(a["layers"][0]["points"][0],b["layers"][0]["points"][0])
        self.assertNotEqual(a["layers"][0]["points"],b["layers"][0]["points"])
        for family,suffix in (("fire","_ember_00"),("smoke","_puff_00")):
            clip=temporal.organic_example(family)
            def particle(t):
                scene,_=temporal.scene_at(clip,t)
                return next(l for l in scene["layers"] if l["id"].endswith(suffix))
            self.assertEqual(particle(0)["opacity"],0)
            self.assertEqual(particle(1)["opacity"],0)
            self.assertLess(particle(.999)["opacity"],.001)
            self.assertGreater(particle(.5)["opacity"],0)
            self.assertLess(particle(.75)["gradient"]["center"][1],
                            particle(.25)["gradient"]["center"][1])

    def test_strict_schema_and_legacy(self):
        for family in temporal.OPERATORS:
            clip=temporal.example(family)
            self.assertEqual(clip["schema"],temporal.SCHEMA)
            scene,recipe=temporal.scene_at(clip,0)
            op=temporal.OPERATORS[family][0]
            layers=[op.make_layer(recipe)] if family=="slime" else op.make_layers(recipe)
            self.assertEqual(scene["layers"],layers)
        clip=temporal.organic_example()
        for motion in ({"cycles":True,"strength":.5},{"cycles":0,"strength":.5},
                       {"cycles":5,"strength":.5},{"cycles":1,"strength":float("nan")},
                       {"cycles":1,"strength":1.1},{"cycles":1,"strength":True}):
            with self.assertRaises(ValueError):
                temporal.validate(dict(clip,motion=motion))
        with self.assertRaises(ValueError):
            temporal.validate(dict(clip,schema=temporal.SCHEMA))
        with self.assertRaises(ValueError):
            temporal.validate(dict(temporal.example("water"),schema=temporal.MOTION_SCHEMA,
                                   motion={"cycles":1,"strength":.5}))
