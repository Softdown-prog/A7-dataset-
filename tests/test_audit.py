import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from a7_dataset.audit import audit, review_sheet, signatures
from a7_dataset.batch import generate

class AuditTests(unittest.TestCase):
    def test_duplicate_lots_and_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a, b = root / "a", root / "b"
            generate(a, 10, 729, 64, maps=True, profile="extended")
            generate(b, 10, 729, 64, profile="extended")
            single = audit([a])
            self.assertEqual(single["counts"]["samples"], 10)
            self.assertFalse(single["exact_duplicates_found"])
            report = audit([a, b])
            self.assertTrue(report["exact_duplicates_found"])
            self.assertEqual(report["counts"]["duplicate_recipe"], 10)
            self.assertEqual(report["counts"]["duplicate_pixels"], 10)
            self.assertEqual(report["counts"]["duplicate_recipe_cross_split"], 0)
            self.assertGreaterEqual(report["counts"]["similar_appearance"], 10)
            review_sheet(a, root / "review.png", 2)
            with Image.open(root / "review.png") as img:
                self.assertEqual(img.size, (240, 1336))
            with self.assertRaises(FileExistsError):
                review_sheet(a, root / "review.png", 2)

    def test_tampering_and_recipes_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = root / "a"
            generate(a, 5, 729, 64, recipes_only=True)
            result = audit([a])
            self.assertEqual(result["counts"]["images"], 0)
            with self.assertRaises(ValueError):
                review_sheet(a, root / "review.png")
            manifest = a / "manifest.jsonl"
            manifest.write_bytes(manifest.read_bytes() + b"\n")
            with self.assertRaises(ValueError):
                audit([a])
            b = root / "b"
            generate(b, 5, 729, 64, maps=True)
            image = next((b / "images").glob("*.png"))
            image.write_bytes(image.read_bytes() + b"tampered")
            with self.assertRaisesRegex(ValueError, "asset hash mismatch"):
                audit([b])

    def test_coarse_candidates(self):
        a = np.zeros((32, 32, 4), dtype=np.uint8)
        a[8:24, 8:24] = [100, 100, 100, 255]
        b = a.copy()
        b[10, 10, :3] = 101
        self.assertEqual(signatures(a), signatures(b))
        b[8:24, 8:24, :3] = 220
        self.assertEqual(signatures(a)[0], signatures(b)[0])
        self.assertNotEqual(signatures(a)[1], signatures(b)[1])
