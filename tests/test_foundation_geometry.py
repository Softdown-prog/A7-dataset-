import json
import tempfile
import unittest
from pathlib import Path
from a7_dataset import foundation_geometry as f

class FoundationTests(unittest.TestCase):
    def test_first_thousand(self):
        spec={"schema":f.REQUEST,"train_seeds":[1001,1002,1003,1004],
              "validation_seeds":[9001],"per_family_per_seed":20}
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"corpus"
            report=f.build(spec,out)
            self.assertEqual(report["count"],1000)
            self.assertEqual(report["splits"]["train"]["count"],800)
            self.assertEqual(report["splits"]["validation"]["count"],200)
            self.assertEqual(set(p.name for p in out.iterdir()),{"corpus.json","train.jsonl","validation.jsonl"})
            self.assertEqual(f.verify(out,"validation")["count"],200)
            (out/"validation.jsonl").unlink()
            self.assertEqual(f.verify(out,"train")["count"],800)
            p=out/"train.jsonl"
            p.write_bytes(p.read_bytes().replace(b'"moveTo"',b'"unknown"',1))
            with self.assertRaises(ValueError):
                f.verify(out,"train")
    def test_math(self):
        for family in f.FAMILIES:
            row=f.make(family,1001,0)
            self.assertEqual(row,f.make(family,1001,0))
            self.assertNotEqual(row["sample_id"],f.make(family,1001,1)["sample_id"])
            self.assertEqual(set(row["input"]),{"family","coordinate_system"})
            f.validate_program(family,row["target"])
        row=f.make("circle",1001,0)
        r=row["target"]["commands"][0]["args"][2]
        self.assertAlmostEqual(row["measurements"]["area"],f.math.pi*r*r)
    def test_bad_config(self):
        with self.assertRaises(ValueError):
            f.config({"schema":f.REQUEST,"train_seeds":[1],"validation_seeds":[1],"per_family_per_seed":1})
