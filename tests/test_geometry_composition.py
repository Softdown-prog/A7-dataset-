import itertools
import math
import tempfile
import unittest
from pathlib import Path
from a7_dataset import geometry_composition as c

class CompositionTests(unittest.TestCase):
    def check_scene(self,t):
        parts={p["id"]:p for p in t["parts"]}
        self.assertEqual(len(parts),len(t["parts"]))
        self.assertEqual(t["layer_order"],list(parts))
        for p in parts.values():
            self.assertGreater(c.area(p["polygon_xy"]),0)
            self.assertTrue(all(.01<=v<=.99 for xy in p["polygon_xy"] for v in xy))
            self.assertEqual(p["program"]["commands"][-1]["op"],"closePath")
        for r in t["relations"]:
            a,b=(parts[r[k]] for k in ("first","second"))
            if r["kind"]=="mirror":
                for x,y in a["polygon_xy"]:
                    self.assertTrue(any(math.dist([2*r["axis_x"]-x,y],q)<c.EPS for q in b["polygon_xy"]))
            else:
                self.assertTrue(c.contains(a["polygon_xy"],r["anchor_xy"]))
                self.assertTrue(c.contains(b["polygon_xy"],r["anchor_xy"]))
                if r["kind"]=="support":
                    self.assertAlmostEqual(a["bounds_xy"][3],b["bounds_xy"][1])
                elif r["kind"]=="touch":
                    self.assertAlmostEqual(a["bounds_xy"][2],b["bounds_xy"][0])
                else:
                    self.assertTrue(all(c.contains(b["polygon_xy"],p) for p in a["polygon_xy"]))
        for z in t["clearance_zones"]:
            x,y,X,Y=z["bounds_xy"]
            self.assertGreater(z["area"],0)
            for p in parts.values():
                u,v,U,V=p["bounds_xy"]
                self.assertTrue(min(X,U)-max(x,u)<=c.EPS or min(Y,V)-max(y,v)<=c.EPS)

    def test_all_families_and_corners(self):
        self.assertEqual(len(c.FAMILIES),10)
        for family in c.FAMILIES:
            for values in itertools.product(*c.RANGES.values()):
                self.check_scene(c.construct(family,dict(zip(c.RANGES,values))))
            row=c.make(family,10001,0)
            self.assertEqual(row,c.make(family,10001,0))
            self.assertEqual(row["target"],c.construct(family,row["input"]["parameters"]))

    def test_reject_invalid(self):
        p=c.make("gate",10001,0)["input"]["parameters"]
        for bad in ({**p,"width":0},{**p,"height":True},{**p,"center_y":float("nan")},{**p,"extra":1}):
            with self.assertRaises(ValueError): c.construct("gate",bad)
        with self.assertRaises(ValueError): c.construct("unknown",p)

    def test_full_corpus(self):
        spec={"schema":c.REQUEST,"train_seeds":[10001,10002,10003,10004],
              "validation_seeds":[10901],"per_family_per_seed":20}
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"corpus"
            self.assertEqual(c.build(spec,out)["count"],1000)
            self.assertEqual(c.verify(out,"validation")["count"],200)
            (out/"validation.jsonl").unlink()
            self.assertEqual(c.verify(out,"train")["count"],800)
            with self.assertRaises(FileExistsError): c.build(spec,out)
            with (out/"train.jsonl").open("ab") as f: f.write(b"{}\n")
            with self.assertRaises(ValueError): c.verify(out,"train")
        with self.assertRaises(ValueError): c.config({**spec,"validation_seeds":[10001]})
