import copy
from io import BytesIO
import unittest

import numpy as np
from PIL import Image

from a7_dataset.batch import digest, recipe_for
from a7_dataset.maps import supervision_maps
from a7_dataset.render import render
from a7_dataset.render_passes import build, preview


def pixels(raw):
    with Image.open(BytesIO(raw)) as image:
        return np.array(image)


class RenderPassTests(unittest.TestCase):
    def test_primitive_matches_legacy(self):
        _, recipe = recipe_for(729, 0, 96, materials=True)
        manifest, channels = build(recipe)
        legacy = supervision_maps(recipe)
        self.assertEqual(channels["beauty"], render(recipe)[0])
        self.assertEqual(channels["height"], legacy["depth"])
        self.assertEqual(channels["normal"], legacy["normal"])
        self.assertEqual(channels["coverage"], legacy["mask"])
        self.assertFalse(manifest["channels"]["camera_depth"]["available"])
        self.assertNotIn("camera_depth", channels)
        for key, raw in channels.items():
            self.assertEqual(manifest["channels"][key]["sha256"], digest(raw))
            self.assertEqual(pixels(raw).shape[:2], (96, 96))
        coverage = pixels(channels["coverage"])
        emission = pixels(channels["emissive"])
        self.assertFalse(emission[..., :3].any())
        self.assertTrue(np.array_equal(emission[..., 3], coverage))
        self.assertTrue(np.array_equal(pixels(channels["albedo"])[..., 3], coverage))
        self.assertFalse(manifest["training_approved"])

    def test_light_independent_channels(self):
        _, recipe = recipe_for(729, 0, 96, materials=True)
        changed = copy.deepcopy(recipe)
        changed["light"] = [0, 0, 1]
        changed["ambient"] = 0.9
        _, a = build(recipe)
        _, b = build(changed)
        self.assertNotEqual(a["beauty"], b["beauty"])
        for key in a.keys() - {"beauty"}:
            self.assertEqual(a[key], b[key], key)

    def test_object_visible_ownership(self):
        _, recipe = recipe_for(729, 1, 96, "objects")
        manifest, channels = build(recipe)
        self.assertEqual(channels["beauty"], render(recipe)[0])
        legacy = supervision_maps(recipe)
        self.assertEqual(channels["part_ids"], legacy["parts"])
        part_ids = pixels(channels["part_ids"])
        material_ids = pixels(channels["material_ids"])
        coverage = pixels(channels["coverage"])
        self.assertTrue(np.array_equal(part_ids > 0, coverage > 0))
        self.assertTrue(np.array_equal(material_ids > 0, coverage > 0))
        for part in manifest["parts"]:
            self.assertTrue(np.all(material_ids[part_ids == part["code"]] == part["material_code"]))

    def test_invalid_recipe_and_panel_route(self):
        with self.assertRaises(ValueError):
            preview({})
        _, recipe = recipe_for(729, 0, 32)
        recipe["size"] = 4096
        with self.assertRaises(ValueError):
            build(recipe)
        from a7_dataset.panel import route
        _, recipe = recipe_for(729, 0, 32)
        self.assertEqual(route(None, "POST", "/api/v1/render-passes-preview",
                               {"recipe": recipe})["manifest"]["schema"], "A7_RENDER_PASSES_V1")
