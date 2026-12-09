import json
import tempfile
import unittest
from pathlib import Path
from io import BytesIO

import numpy as np
from PIL import Image

from a7_dataset.batch import generate, recipe_for, digest
from a7_dataset.geometry import SPLITS
from a7_dataset.maps import supervision_maps
from a7_dataset.render import render, fields

def decode(data):
    with Image.open(BytesIO(data)) as image:
        return np.array(image)

class MapTests(unittest.TestCase):
    def test_maps_match_geometry(self):
        for i, family in enumerate(SPLITS):
            _, recipe = recipe_for(729, i, 96)
            maps = supervision_maps(recipe)
            mask = decode(maps["mask"])
            depth = decode(maps["depth"])
            normal = decode(maps["normal"])
            _, rgba = render(recipe)
            height, inside, vectors = fields(recipe)
            self.assertEqual(mask.shape, (96, 96))
            self.assertTrue(np.array_equal(mask, rgba[..., 3]))
            self.assertTrue(np.array_equal(normal[..., 3], mask))
            self.assertTrue(np.all(depth[~inside] == 0))
            self.assertTrue(np.all(normal[~inside] == 0))
            self.assertGreater(depth.max(), 1000)
            self.assertLessEqual(depth.max(), 65535)
            self.assertLessEqual(np.max(np.abs(depth[inside] / 65535 - height[inside] / recipe["depth"])), 1 / 65535)
            self.assertLessEqual(np.max(np.abs(normal[inside, :3] / 127.5 - 1 - vectors[inside])), 1 / 127.5)
            if family == "ring":
                self.assertEqual(mask[48, 48], 0)
            self.assertEqual(maps, supervision_maps(recipe))

    def test_batch_compatibility_and_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            generate(root / "plain", 5, 729, 64)
            summary = generate(root / "mapped", 5, 729, 64, maps=True)
            self.assertTrue(summary["maps"])
            def rows(name):
                return [json.loads(s) for s in (root / name / "manifest.jsonl").read_text().splitlines()]
            for plain, mapped in zip(rows("plain"), rows("mapped")):
                maps = mapped.pop("maps")
                self.assertEqual(plain, mapped)
                self.assertEqual(set(maps), {"mask", "depth", "normal"})
                for item in maps.values():
                    self.assertEqual(digest((root / "mapped" / item["path"]).read_bytes()), item["sha256"])
            with self.assertRaises(ValueError):
                generate(root / "invalid", 5, 729, 64, recipes_only=True, maps=True)
            self.assertFalse((root / "invalid").exists())
