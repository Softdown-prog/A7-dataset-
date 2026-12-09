import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from a7_dataset.audit import audit, review_sheet
from a7_dataset.batch import generate, recipe_for, replay
from a7_dataset.geometry import EXTENDED_SPLITS
from a7_dataset.maps import supervision_maps
from a7_dataset.materials import MATERIALS, apply_material
from a7_dataset.render import render

class MaterialTests(unittest.TestCase):
    def test_materials_preserve_geometry(self):
        _, base = recipe_for(729, 0, 96)
        original, rgba = render(base)
        baseline_maps = supervision_maps(base)
        results = set()
        for name in MATERIALS:
            recipe = apply_material(base, name, 42)
            png, image = render(recipe)
            self.assertEqual(png, render(recipe)[0])
            self.assertNotEqual(png, original)
            self.assertTrue(np.array_equal(rgba[..., 3], image[..., 3]))
            self.assertEqual(baseline_maps, supervision_maps(recipe))
            self.assertTrue(np.all(image[image[..., 3] == 0] == 0))
            results.add(png)
        self.assertEqual(len(results), 5)

    def test_balanced_batch_and_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = root / "batch"
            summary = generate(a, 50, 729, 64, maps=True, profile="extended", materials=True)
            self.assertEqual(summary["materials"], dict.fromkeys(MATERIALS, 10))
            rows = [json.loads(line) for line in (a / "manifest.jsonl").read_text().splitlines()]
            pairs = {(r["family"], r["recipe"]["material"]["name"]) for r in rows}
            self.assertEqual(len(pairs), len(MATERIALS) * len(EXTENDED_SPLITS))
            self.assertTrue(all(r["split"] == EXTENDED_SPLITS[r["family"]] for r in rows))
            report = audit([a])
            self.assertFalse(report["exact_duplicates_found"])
            self.assertEqual(report["materials"], summary["materials"])
            replay(a / "manifest.jsonl", 49, root / "replay.png")
            self.assertEqual((root / "replay.png").read_bytes(), (a / rows[49]["image"]).read_bytes())
            review_sheet(a, root / "materials.png", 3, True)
            with Image.open(root / "materials.png") as sheet:
                self.assertEqual(sheet.size, (352, 676))
            with self.assertRaises(ValueError):
                generate(root / "bad", 10, 729, 64, profile="extended", materials=True)

    def test_recipes_only_and_invalid_material(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            summary = generate(root / "r", 25, 42, 32, recipes_only=True, materials=True)
            self.assertEqual(audit([root / "r"])["materials"], summary["materials"])
        _, recipe = recipe_for(729, 0, 96, materials=True)
        recipe["material"]["strength"] = float("nan")
        with self.assertRaises(ValueError):
            render(recipe)
