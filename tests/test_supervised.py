import json
import tempfile
import unittest
from pathlib import Path

from a7_dataset.batch import generate, digest, json_bytes
from a7_dataset.supervised import export_supervised, SPLITS
from a7_dataset.render import render

class SupervisedTests(unittest.TestCase):
    def test_mixed_corpus_and_reproducibility(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a, b = root / "geometry", root / "objects"
            generate(a, 10, 729, 64, profile="extended", recipes_only=True)
            generate(b, 12, 729, 96, profile="objects-v2", maps=True)
            result = export_supervised([a, b], root / "corpus")
            again = export_supervised([a, b], root / "again")
            self.assertEqual(result, again)
            self.assertEqual(result["count"], 22)
            self.assertFalse(result["training_approved"])
            self.assertEqual([result["splits"][s]["count"] for s in SPLITS], [14, 4, 4])
            families = {}
            for split in SPLITS:
                raw = (root / "corpus" / f"{split}.jsonl").read_bytes()
                self.assertEqual(digest(raw), result["splits"][split]["sha256"])
                self.assertEqual(raw, (root / "again" / f"{split}.jsonl").read_bytes())
                for line in raw.splitlines():
                    row = json.loads(line)
                    attrs = row["input"]["attributes"]
                    recipe = row["target"]["recipe"]
                    self.assertEqual(row["split"], split)
                    self.assertEqual(digest(json_bytes(recipe)), row["sample_id"])
                    self.assertEqual(families.setdefault(attrs["category"], split), split)
                    self.assertNotIn("seed", row["input"])
                    self.assertNotIn("recipe", row["input"])
                    self.assertEqual(row["input"]["language"], "pt-BR")
                    self.assertTrue(render(recipe)[0])
            with self.assertRaises(FileExistsError):
                export_supervised([a], root / "corpus")

    def test_duplicate_and_modified_schedule_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = root / "batch"
            generate(a, 5, 729, 64, recipes_only=True)
            with self.assertRaisesRegex(ValueError, "duplicate recipe"):
                export_supervised([a, a], root / "duplicate")
            self.assertFalse((root / "duplicate").exists())
            manifest = a / "manifest.jsonl"
            rows = [json.loads(line) for line in manifest.read_bytes().splitlines()]
            rows[0]["recipe"]["rx"] = .5
            rows[0]["id"] = digest(json_bytes(rows[0]["recipe"]))
            raw = b"".join(json_bytes(row) + b"\n" for row in rows)
            manifest.write_bytes(raw)
            summary = json.loads((a / "batch.json").read_bytes())
            summary["manifest_sha256"] = digest(raw)
            (a / "batch.json").write_bytes(json_bytes(summary))
            with self.assertRaisesRegex(ValueError, "original formula schedule"):
                export_supervised([a], root / "modified")
            self.assertFalse((root / "modified").exists())
