import json
import tempfile
import unittest
from pathlib import Path
from a7_dataset import organic_in_domain as corpus
from a7_dataset.organic_batch import PROFILES
from a7_dataset.batch import digest,json_bytes

class InDomainTests(unittest.TestCase):
    def test_balanced_seeds_and_split_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"corpus"
            r=corpus.build(out,[729,730],[8101],size=64)
            self.assertEqual(r["count"],18)
            self.assertEqual(r["splits"]["train"]["count"],12)
            self.assertEqual(r["splits"]["validation"]["count"],6)
            rows={}
            for split in corpus.SPLITS:
                raw=(out/split/"samples.jsonl").read_bytes()
                rows[split]=[json.loads(line) for line in raw.splitlines()]
                self.assertEqual(digest(raw),r["splits"][split]["sha256"])
                for row in rows[split]:
                    self.assertEqual(PROFILES[row["profile"]].FAMILIES[row["input"]["family"]],"train")
                    self.assertFalse(row["training_approved"])
            for field in ("sample_id","rgba_sha256"):
                self.assertFalse({x[field] for x in rows["train"]}&{x[field] for x in rows["validation"]})
            self.assertEqual({x["provenance"]["global_seed"] for x in rows["validation"]},{8101})
            self.assertEqual(corpus.verify_split(out,"validation")["count"],6)
            (out/"validation"/"samples.jsonl").unlink()
            self.assertEqual(corpus.verify_split(out,"train")["count"],12)
            self.assertFalse((out/"test").exists())
            with self.assertRaises(ValueError):
                corpus.verify_split(out,"test")

    def test_rejections(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for train,val,profiles in (([1],[1],("rock-v1",)),([1,1],[2],("rock-v1",)),
                    ([1],[2],("surface-v1","rock-v1"))):
                with self.assertRaises(ValueError):
                    corpus.build(root/"bad",train,val,profiles=profiles)
            out=root/"legacy"
            corpus.build(out,[1],[2],size=64,profiles=("surface-v1",))
            with self.assertRaises(FileExistsError):
                corpus.build(out,[1],[2],size=64,profiles=("surface-v1",))
            manifest=out/"train"/"samples.jsonl"
            rows=[json.loads(x) for x in manifest.read_bytes().splitlines()]
            rows[0]["provenance"]["global_seed"]=2
            raw=b"".join(json_bytes(x)+b"\n" for x in rows)
            manifest.write_bytes(raw)
            report=json.loads((out/"corpus.json").read_bytes())
            report["splits"]["train"]["sha256"]=digest(raw)
            (out/"corpus.json").write_bytes(json_bytes(report))
            with self.assertRaisesRegex(ValueError,"seed schedule"):
                corpus.verify_split(out,"train")
