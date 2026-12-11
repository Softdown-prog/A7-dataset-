import tempfile
import unittest
from pathlib import Path
from a7_dataset import geometry_assemblies as a

class AssemblyTests(unittest.TestCase):
    def test_all_layouts(self):
        for family in a.FAMILIES:
            row=a.make(family,5001,0)
            self.assertEqual(row,a.make(family,5001,0))
            self.assertNotEqual(row["sample_id"],a.make(family,5001,1)["sample_id"])
            target=row["target"]
            parts={p["id"]:p for p in target["parts"]}
            self.assertEqual(len(target["contacts"]),len(parts)-1)
            for j in target["contacts"]:
                for key in ("parent","child"):
                    self.assertTrue(a.contains(parts[j[key]]["front_outline_xy"],j["anchor_xy"]))
            self.assertEqual(target["projection_scope"],"per_part_no_global_occlusion")
            for p in parts.values():
                self.assertTrue(p["projection"]["visible_faces"])
                self.assertTrue(all(.01<=x<=.99 for q in p["projection"]["projected_xy"] for x in q))
    def test_openings(self):
        for f in ("arch","bridge"):
            t=a.make(f,5001,0)["target"]
            self.assertTrue(t["opening_probes_xy"])
            for q in t["opening_probes_xy"]:
                self.assertFalse(any(a.contains(p["front_outline_xy"],q) for p in t["parts"]))
    def test_bad_polygon(self):
        with self.assertRaises(ValueError):
            a.convex([(0,0),(1,1),(0,1),(1,0)])
    def test_corpus(self):
        spec={"schema":a.REQUEST,"train_seeds":[5001,5002,5003,5004],
              "validation_seeds":[9501],"per_family_per_seed":20}
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"corpus";r=a.build(spec,out)
            self.assertEqual(r["count"],1000)
            self.assertEqual(a.verify(out,"validation")["count"],200)
            (out/"validation.jsonl").unlink()
            self.assertEqual(a.verify(out,"train")["count"],800)
            p=out/"train.jsonl";p.write_bytes(p.read_bytes().replace(b'"sword"',b'"bad"',1))
            with self.assertRaises(ValueError):
                a.verify(out,"train")
        with self.assertRaises(ValueError):
            a.config({**spec,"validation_seeds":[5001]})
