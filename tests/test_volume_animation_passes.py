"""Real small CPU raster tests, not artistic approval."""
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image

from a7_dataset.batch import digest
from a7_dataset.volume_engine import volume_animation_passes as passes
from a7_dataset.volume_engine import volume_animation_preview as legacy
from test_volume_animation_preview import fixture


def pixels(raw):
    with Image.open(BytesIO(raw)) as image:
        return np.array(image)


class AnimationPassTests(unittest.TestCase):
    def test_all_frames_share_interval_and_match_legacy(self):
        recipe,clip = fixture()
        recipe["materialProfiles"] = {"blue":{"emission":.5}}
        spec = {"contract":"A7_VOLUME_MASK_SPEC_V1",
                "slots":{"body":["base"],"equipment":["arm"]}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old, = legacy.run(recipe,[clip],root/"old",32)
            result = passes.export(recipe,clip,root/"new",32,mask_spec=spec)
            self.assertEqual(result["atlas_size"],[128,128])
            self.assertTrue(result["atlas_layout_only"])
            for row,direction in enumerate(result["row_order"]):
                for index,entry in enumerate(result["directions"][direction]):
                    path = root/"new"/entry["manifest"]
                    raw = path.read_bytes()
                    self.assertEqual(digest(raw),entry["sha256"])
                    m = json.loads(raw)
                    self.assertEqual(m["camera_depth"]["range"],result["depth_range"])
                    self.assertEqual(m["frame"],index)
                    self.assertEqual(m["atlas_rect"],[32*index,32*row,32,32])
                    self.assertEqual(m["mask_groups"]["slots"]["equipment"],[2])
                    def get(k):
                        raw = (path.parent/m["channels"][k]["path"]).read_bytes()
                        self.assertEqual(digest(raw),m["channels"][k]["sha256"])
                        return pixels(raw)
                    beauty = get("beauty")
                    self.assertTrue(np.array_equal(beauty,pixels((root/"old"/clip["id"]/
                                          old["directions"][direction][index]).read_bytes())))
                    ids = get("part_ids")
                    self.assertTrue(np.array_equal(ids>0,get("coverage")>0))
                    self.assertFalse(get("emissive")[ids!=2,:3].any())
            with self.assertRaises(FileExistsError):
                passes.export(recipe,clip,root/"new",32)

    def test_preview_and_invalid_ranges(self):
        recipe,clip = fixture()
        from a7_dataset.panel import route
        data = {"recipe":recipe,"clip":clip,"direction":"east","frame":2,"size":32}
        result = route(None,"POST","/api/v1/volume-animation-passes-preview",data)
        self.assertEqual(result["manifest"]["clip"]["time"],.5)
        self.assertEqual(result["manifest"]["frame"],2)
        with self.assertRaises(ValueError):
            passes.preview(dict(data,frame=4))
        with self.assertRaises(ValueError):
            passes.preview(dict(data,depth_range=[-.001,.001]))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/"invalid"
            with self.assertRaises(ValueError):
                passes.export(recipe,clip,out,32,depth_range=[-.001,.001])
            self.assertFalse(out.exists())
