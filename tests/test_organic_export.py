import json
from pathlib import Path
import tempfile
import unittest
from a7_dataset import organic_batch, organic_export
from a7_dataset.batch import digest, json_bytes

class OrganicExportTests(unittest.TestCase):
    def test_four_profiles_and_test_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            batches=[]
            for p in ("surface-v1","wood-v1","foliage-v1","rock-v1"):
                b=root/p
                organic_batch.generate(b,4,729,64,recipes_only=p=="wood-v1",profile=p)
                # An ordinary export must not require access to the test file.
                (b/"test.jsonl").unlink()
                batches.append(b)
            result=organic_export.export(batches,root/"train")
            self.assertEqual(result["count"],8)
            self.assertFalse(result["test_accessed"])
            self.assertFalse(result["training_approved"])
            val=organic_export.export(batches,root/"val","validation")
            self.assertEqual(val["count"],4)
            raw=(root/"train"/"samples.jsonl").read_bytes()
            self.assertEqual(digest(raw),result["samples_sha256"])
            for row in map(json.loads,raw.splitlines()):
                self.assertEqual(row["split"],"train")
                self.assertEqual(row["material_labels"],organic_batch.PROFILE_CONTRACTS[row["profile"]][2])
                for a in row["assets"].values():
                    data=(root/"train"/a["path"]).read_bytes()
                    self.assertEqual(digest(data),a["sha256"])
                    self.assertEqual(len(data),a["bytes"])
            with self.assertRaisesRegex(ValueError,"explicit"):
                organic_export.export(batches,root/"test","test")

    def test_final_test_and_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); b=root/"batch"
            organic_batch.generate(b,4,729,64,profile="rock-v1")
            result=organic_export.export([b],root/"final","test",True)
            self.assertTrue(result["test_accessed"])
            manifest=b/"train.jsonl"
            rows=[json.loads(x) for x in manifest.read_bytes().splitlines()]
            rows[0]["provenance"]["local_seed"]+=1
            raw=b"".join(json_bytes(r)+b"\n" for r in rows)
            manifest.write_bytes(raw)
            report=json.loads((b/"batch.json").read_bytes())
            report["splits"]["train"]["sha256"]=digest(raw)
            (b/"batch.json").write_bytes(json_bytes(report))
            with self.assertRaisesRegex(ValueError,"deterministic"):
                organic_export.export([b],root/"invalid")
            self.assertFalse((root/"invalid").exists())

    def test_duplicates_and_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name in ("a","b"):
                organic_batch.generate(root/name,4,729,64,profile="foliage-v1")
            with self.assertRaisesRegex(ValueError,"duplicate"):
                organic_export.export([root/"a",root/"b"],root/"duplicate")
            row=json.loads((root/"a"/"train.jsonl").read_bytes().splitlines()[0])
            (root/"a"/row["assets"]["parts"]["path"]).write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError,"source map"):
                organic_export.export([root/"a"],root/"invalid")

    def test_refinement_profiles_separate_from_legacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for p in ("wood-v1","wood-v2","foliage-v2"):
                organic_batch.generate(root/p,4,729,64,profile=p)
            result=organic_export.export([root/"wood-v2",root/"foliage-v2"],root/"v2")
            self.assertEqual(result["count"],4)
            with self.assertRaisesRegex(ValueError,"correlated"):
                organic_export.export([root/"wood-v1",root/"wood-v2"],root/"mixed")
            self.assertFalse((root/"mixed").exists())
