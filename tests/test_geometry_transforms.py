import tempfile
import unittest
from pathlib import Path
from a7_dataset import geometry_transforms as t

class TransformTests(unittest.TestCase):
    def test_exact_examples(self):
        self.assertEqual(t.apply([2,0,0,3,5,7],[1,2]),[7,13])
        self.assertTrue(t.same(t.apply(t.inverse([2,0,0,3,5,7]),[7,13]),[1,2]))
        self.assertEqual(t.multiply([2,0,0,2,0,0],[1,0,0,1,1,1]),[2,0,0,2,2,2])
        l,r=t.split_curve([[0,0],[1,2],[2,0]],.5)
        self.assertEqual(l,[[0,0],[.5,1],[1,1]])
        self.assertEqual(r,[[1,1],[1.5,1],[2,0]])
        with self.assertRaises(ValueError):
            t.inverse([0,0,0,0,0,0])
    def test_thousand(self):
        spec={"schema":t.REQUEST,"train_seeds":[2001,2002,2003,2004],
              "validation_seeds":[9201],"per_family_per_seed":20}
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"corpus";r=t.build(spec,out)
            self.assertEqual(r["count"],1000)
            self.assertEqual(t.verify(out,"validation")["count"],200)
            (out/"validation.jsonl").unlink()
            self.assertEqual(t.verify(out,"train")["count"],800)
            p=out/"train.jsonl";p.write_bytes(p.read_bytes().replace(b'"translate"',b'"broken"',1))
            with self.assertRaises(ValueError):
                t.verify(out,"train")
    def test_seed_isolation(self):
        with self.assertRaises(ValueError):
            t.config({"schema":t.REQUEST,"train_seeds":[1],"validation_seeds":[1],"per_family_per_seed":1})
        for f in t.FAMILIES:
            self.assertEqual(t.make(f,2001,0),t.make(f,2001,0))
            self.assertNotEqual(t.make(f,2001,0)["sample_id"],t.make(f,2001,1)["sample_id"])
