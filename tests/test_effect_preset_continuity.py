"""Regression for the five default 96 px studies, not general art approval."""
import base64
from copy import deepcopy
from io import BytesIO
import unittest

import numpy as np
from PIL import Image

from a7_dataset import drawing_effect_animation as temporal
from a7_dataset.effect_quality import Quality


def measure(clip):
    quality=Quality(clip["loop"])
    hashes=[]
    for index in range(clip["frame_count"]):
        frame=temporal.preview({"clip":clip,"frame":index})
        raw=base64.b64decode(frame["image"]["png_base64"],validate=True)
        hashes.append(temporal.digest(raw))
        with Image.open(BytesIO(raw)) as image:
            if image.mode!="RGBA" or image.size!=(96,96):
                raise ValueError("unexpected preset PNG")
            quality.add(np.array(image))
    return quality.report(),hashes


class EffectPresetContinuityTests(unittest.TestCase):
    def test_default_studies_and_legacy_tracks(self):
        for family in temporal.OPERATORS:
            with self.subTest(family=family):
                clip=temporal.example(family)
                original=deepcopy(clip)
                legacy=deepcopy(clip)
                for keys in legacy["tracks"].values():
                    keys[1][0]=.5
                for study in (legacy,clip):
                    timeline=temporal.validate_timeline(study)
                    self.assertTrue(timeline["endpoint_scene_equal"])
                    self.assertTrue(timeline["topology_stable"])
                before,old_hashes=measure(legacy)
                after,new_hashes=measure(clip)
                self.assertEqual(after["unique_visual_frames"],12)
                self.assertEqual(after["blank_frames"],[])
                self.assertEqual(after["edge_contact_frames"],[])
                self.assertEqual(old_hashes[0],new_hashes[0])
                self.assertLessEqual(after["loop_seam_delta"],before["loop_seam_delta"]*1.05)
                self.assertLessEqual(after["max_adjacent_delta"],before["max_adjacent_delta"]*1.05)
                if family=="water":
                    self.assertEqual(old_hashes,new_hashes)
                self.assertEqual(clip,original)
