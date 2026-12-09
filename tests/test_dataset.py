import json
import tempfile
import unittest
from pathlib import Path
from io import BytesIO
import numpy as np
from PIL import Image
from a7_dataset.batch import generate, replay, recipe_for, digest
from a7_dataset.geometry import SPLITS
from a7_dataset.render import render

class DatasetTests(unittest.TestCase):
    def test_surfaces(self):
        for i, family in enumerate(SPLITS):
            _, recipe = recipe_for(729, i, 96)
            png, rgba = render(recipe)
            self.assertEqual(recipe["formula"], family)
            self.assertEqual(Image.open(BytesIO(png)).mode, "RGBA")
            self.assertEqual(rgba.shape, (96, 96, 4))
            mask = rgba[..., 3] == 255
            self.assertTrue(mask.any())
            self.assertFalse(mask[0].any())
            self.assertTrue(np.all(rgba[~mask] == 0))
            self.assertGreater(np.unique(rgba[mask, :3], axis=0).shape[0], 2)
            if family == "ring":
                self.assertFalse(mask[48, 48])

    def test_batch_and_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a, b = root / "a", root / "b"
            first = generate(a, 15, 729, 64)
            second = generate(b, 15, 729, 64)
            self.assertEqual(first, second)
            self.assertEqual(first["splits"], {"train": 9, "validation": 3, "test": 3})
            raw = (a / "manifest.jsonl").read_bytes()
            self.assertEqual(raw, (b / "manifest.jsonl").read_bytes())
            self.assertEqual(digest(raw), first["manifest_sha256"])
            rows = [json.loads(line) for line in raw.splitlines()]
            for row in rows:
                self.assertEqual(row["split"], SPLITS[row["family"]])
                self.assertEqual(digest((a / row["image"]).read_bytes()), row["image_sha256"])
            self.assertEqual(len({r["id"] for r in rows}), 15)
            replay(a / "manifest.jsonl", 0, root / "replay.png")
            self.assertEqual((root / "replay.png").read_bytes(), (a / rows[0]["image"]).read_bytes())
            with self.assertRaises(FileExistsError):
                generate(a, 5, 729, 64)

    def test_recipes_only_and_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "recipes"
            generate(output, 5, 42, 32, True)
            rows = [json.loads(line) for line in (output / "manifest.jsonl").read_text().splitlines()]
            self.assertTrue(all(r["image"] is None and r["image_sha256"] is None for r in rows))
            self.assertFalse((output / "images").exists())
            replay(output / "manifest.jsonl", 0, root / "preview.png")
            self.assertTrue((root / "preview.png").exists())
            with self.assertRaises(ValueError):
                generate(root / "invalid", 4, 42, 32)
            self.assertFalse((root / "invalid").exists())
