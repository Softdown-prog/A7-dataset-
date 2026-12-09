import json
import tempfile
import unittest
from pathlib import Path
from io import BytesIO
from copy import deepcopy

import numpy as np
from PIL import Image

from a7_dataset.batch import generate, recipe_for, replay
from a7_dataset.audit import audit, review_sheet
from a7_dataset.geometry import OBJECT_SPLITS
from a7_dataset.composition import assemble
from a7_dataset.render import render
from a7_dataset.maps import supervision_maps

class CompositionTests(unittest.TestCase):
    def test_parts_and_reproducibility(self):
        for seed in (1, 729, 1203, 808):
            for i, family in enumerate(OBJECT_SPLITS):
                _, recipe = recipe_for(seed, i, 64, "objects")
                h, mask, normal, labels, image = assemble(recipe, shaded=True)
                self.assertEqual(recipe["formula"], family)
                self.assertEqual(set(np.unique(labels[mask])), set(range(1, len(recipe["parts"]) + 1)))
                self.assertTrue(np.array_equal(mask, image[..., 3] > 0))
                self.assertTrue(np.all(image[~mask] == 0))
                self.assertGreater(h.max(), 0)
                self.assertTrue(np.allclose(np.linalg.norm(normal[mask], axis=1), 1))
                png, rgba = render(recipe)
                self.assertEqual(png, render(recipe)[0])
                self.assertTrue(np.array_equal(rgba, image))
                with Image.open(BytesIO(supervision_maps(recipe)["parts"])) as m:
                    self.assertTrue(np.array_equal(np.array(m), labels))
                bad = deepcopy(recipe)
                bad["parts"][1]["parent"] = "absent"
                with self.assertRaises(ValueError):
                    assemble(bad)

    def test_batch_maps_audit_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = root / "objects"
            summary = generate(a, 12, 729, 96, maps=True, profile="objects")
            self.assertEqual(summary["splits"], {"train": 8, "validation": 2, "test": 2})
            rows = [json.loads(s) for s in (a / "manifest.jsonl").read_text().splitlines()]
            self.assertTrue(all("parts" in r["maps"] for r in rows))
            self.assertFalse(audit([a])["exact_duplicates_found"])
            replay(a / "manifest.jsonl", 3, root / "replay.png")
            self.assertEqual((root / "replay.png").read_bytes(), (a / rows[3]["image"]).read_bytes())
            review_sheet(a, root / "review.png")
            with Image.open(root / "review.png") as sheet:
                self.assertEqual(sheet.size, (352, 808))
            with self.assertRaises(ValueError):
                generate(root / "bad", 6, 729, 32, profile="objects")
            with self.assertRaises(ValueError):
                generate(root / "bad", 6, 729, 96, profile="objects", materials=True)
            r = root / "recipes"
            generate(r, 6, 729, 96, recipes_only=True, profile="objects")
            self.assertEqual(audit([r])["counts"]["images"], 0)
