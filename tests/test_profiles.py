import json
import tempfile
import unittest
from pathlib import Path
from io import BytesIO

import numpy as np
from PIL import Image
from a7_dataset.batch import generate, recipe_for, replay
from a7_dataset.geometry import SPLITS, EXTENDED_SPLITS, surface
from a7_dataset.maps import supervision_maps
from a7_dataset.render import render

class ProfileTests(unittest.TestCase):
    def test_classic_unchanged_schedule(self):
        self.assertEqual(tuple(SPLITS), ("ellipsoid", "capsule", "bevel", "cone", "ring"))
        for index in range(25):
            self.assertEqual(recipe_for(729, index, 96), recipe_for(729, index, 96, "classic"))
        for index in range(5):
            self.assertEqual(recipe_for(729, index, 96), recipe_for(729, index, 96, "extended"))

    def test_new_shapes_and_maps(self):
        for index, family in enumerate(EXTENDED_SPLITS):
            for seed in (1, 729, 1203):
                _, recipe = recipe_for(seed, index, 96, "extended")
                height, inside = surface(recipe)
                self.assertEqual(recipe["formula"], family)
                self.assertTrue(np.isfinite(height).all())
                self.assertGreater(inside.sum(), 30)
                self.assertGreater(height[inside].max(), 0)
                self.assertLessEqual(height.max(), recipe["depth"])
                self.assertFalse(inside[[0, -1], :].any())
                self.assertFalse(inside[:, [0, -1]].any())
                _, rgba = render(recipe)
                maps = supervision_maps(recipe)
                with Image.open(BytesIO(maps["mask"])) as image:
                    self.assertTrue(np.array_equal(np.array(image), rgba[..., 3]))
                self.assertGreater(np.unique(rgba[inside, :3], axis=0).shape[0], 2)
                if family in ("ring", "crescent"):
                    self.assertFalse(inside[48, 48])

    def test_extended_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch = root / "batch"
            result = generate(batch, 20, 729, 96, maps=True, profile="extended")
            self.assertEqual(result["splits"], {"train": 12, "validation": 4, "test": 4})
            self.assertEqual(result["families"], dict.fromkeys(EXTENDED_SPLITS, 2))
            rows = [json.loads(line) for line in (batch / "manifest.jsonl").read_text().splitlines()]
            for row in rows:
                self.assertEqual(row["split"], EXTENDED_SPLITS[row["family"]])
            replay(batch / "manifest.jsonl", 9, root / "replay.png")
            self.assertEqual((root / "replay.png").read_bytes(), (batch / rows[9]["image"]).read_bytes())
            with self.assertRaises(ValueError):
                generate(root / "invalid", 5, 729, 96, profile="extended")
            self.assertFalse((root / "invalid").exists())
