import tempfile
import unittest
from pathlib import Path
from a7_dataset import geometry_volume as v

class VolumeTests(unittest.TestCase):
    def test_known_volumes(self):
        for family,expected in (("box",6),("roof_wedge",3),("pyramid",2),("octahedron",1)):
            p,f,a=v.mesh(family,{"width":1,"depth":2,"height":3})
            _,_,_,actual=v.orient_and_check(p,f)
            self.assertAlmostEqual(expected,actual)
            self.assertAlmostEqual(a,actual)
        p,f,_=v.mesh("box",{"width":1,"depth":2,"height":3})
        with self.assertRaises(ValueError):
            v.orient_and_check(p,f[:-1])
    def test_projection(self):
        for family in v.FAMILIES:
            row=v.make(family,4001,0)
            self.assertEqual(row,v.make(family,4001,0))
            self.assertNotEqual(row["sample_id"],v.make(family,4001,1)["sample_id"])
            self.assertGreater(row["measurements"]["mesh_volume"],0)
            self.assertGreater(row["measurements"]["silhouette_area"],0)
            self.assertTrue(all(.01<=x<=.99 for p in row["target"]["projected_xy"] for x in p))
    def test_corpus(self):
        spec={"schema":v.REQUEST,"train_seeds":[4001,4002,4003,4004],
              "validation_seeds":[9401],"per_family_per_seed":20}
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"corpus";r=v.build(spec,out)
            self.assertEqual(r["count"],1000)
            self.assertEqual(v.verify(out,"validation")["count"],200)
            (out/"validation.jsonl").unlink()
            self.assertEqual(v.verify(out,"train")["count"],800)
            p=out/"train.jsonl";p.write_bytes(p.read_bytes().replace(b'"box"',b'"bad"',1))
            with self.assertRaises(ValueError):
                v.verify(out,"train")
        with self.assertRaises(ValueError):
            v.config({**spec,"validation_seeds":[4001]})
