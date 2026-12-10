import json
from pathlib import Path
import tempfile
import unittest

from a7_dataset import organic_batch, organic_audit
from a7_dataset.batch import digest


class OrganicAuditTests(unittest.TestCase):
    def test_valid_batches_and_duplicate_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            organic_batch.generate(root / "a", 8, 729, 64, review=True)
            organic_batch.generate(root / "b", 8, 8101, 64, recipes_only=True)
            result = organic_audit.audit([root / "a", root / "b"])
            self.assertEqual(result["count"], 16)
            self.assertEqual(result["splits"], {"train": 8, "validation": 4, "test": 4})
            self.assertFalse(result["training_approved"])
            with self.assertRaisesRegex(ValueError, "duplicate"):
                organic_audit.audit([root / "a", root / "a"])

    def test_corrupt_asset(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "batch"
            organic_batch.generate(root, 4, 729, 64)
            row = json.loads((root / "train.jsonl").read_bytes().splitlines()[0])
            file = root / row["assets"]["normal"]["path"]
            file.write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "asset hash"):
                organic_audit.audit([root])

    def test_rehashed_wrong_split(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "batch"
            organic_batch.generate(root, 4, 729, 64, recipes_only=True)
            manifest = root / "train.jsonl"
            rows = [json.loads(line) for line in manifest.read_bytes().splitlines()]
            rows[0]["split"] = "test"
            raw = b"".join(json.dumps(row).encode() + b"\n" for row in rows)
            manifest.write_bytes(raw)
            report = json.loads((root / "batch.json").read_bytes())
            report["splits"]["train"]["sha256"] = digest(raw)
            (root / "batch.json").write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, "family split"):
                organic_audit.audit([root])

    def test_manifest_corruption(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "batch"
            organic_batch.generate(root, 4, 729, 64, recipes_only=True)
            with (root / "train.jsonl").open("ab") as stream:
                stream.write(b"\n")
            with self.assertRaisesRegex(ValueError, "manifest hash"):
                organic_audit.audit([root])
