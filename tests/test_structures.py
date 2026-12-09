import json
import tempfile
import unittest
from pathlib import Path
from copy import deepcopy

from a7_dataset.batch import generate, recipe_for, replay
from a7_dataset.audit import audit
from a7_dataset.composition import assemble
from a7_dataset.geometry import OBJECT_SPLITS
from a7_dataset.structures import VARIANTS
from a7_dataset.render import render

class StructureTests(unittest.TestCase):
    def test_all_contacts_and_variants(self):
        for seed in (1, 729, 1203):
            for size in (64, 96):
                for i, family in enumerate(OBJECT_SPLITS):
                    _, original = recipe_for(seed, i, size, "objects")
                    self.assertEqual(original["version"], 1)
                    _, standard = recipe_for(seed, i, size, "objects-v2")
                    _, alternate = recipe_for(seed, i + len(OBJECT_SPLITS), size, "objects-v2")
                    self.assertEqual((standard["variant"], alternate["variant"]), VARIANTS)
                    self.assertEqual(standard["formula"], family)
                    for recipe in (standard, alternate):
                        assemble(recipe)
                        self.assertEqual(len(recipe["sockets"]), len(recipe["parts"]) - 1)
                        self.assertEqual(render(recipe)[0], render(recipe)[0])
                        bad = deepcopy(recipe)
                        bad["sockets"][0]["pixel"] = [0, 0]
                        with self.assertRaisesRegex(ValueError, "socket outside shared contact"):
                            assemble(bad)
                    shape = lambda r: [(p["id"], p["primitive"]["formula"]) for p in r["parts"]]
                    if family != "tree":
                        self.assertNotEqual(shape(standard), shape(alternate))

    def test_batch_and_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch = root / "v2"
            summary = generate(batch, 12, 729, 96, maps=True, profile="objects-v2")
            self.assertEqual(summary["splits"], {"train": 8, "validation": 2, "test": 2})
            rows = [json.loads(line) for line in (batch / "manifest.jsonl").read_text().splitlines()]
            self.assertEqual(len({(r["family"], r["recipe"]["variant"]) for r in rows}), 12)
            self.assertFalse(audit([batch])["exact_duplicates_found"])
            replay(batch / "manifest.jsonl", 11, root / "replay.png")
            self.assertEqual((root / "replay.png").read_bytes(), (batch / rows[11]["image"]).read_bytes())
            with self.assertRaises(ValueError):
                generate(root / "bad", 6, 729, 96, profile="objects-v2")
