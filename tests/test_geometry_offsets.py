import itertools
from pathlib import Path
import tempfile
import unittest
from a7_dataset import geometry_offsets as o

class OffsetTests(unittest.TestCase):
    def test_independent_small_grid(self):
        for family,(op,raw,d,outer,holes) in o.LAYOUTS.items():
            with self.subTest(family=family):
                rects=[[x+5,y+5,X+5,Y+5] for x,y,X,Y in raw]
                src={(i,j) for x,y,X,Y in rects for i in range(x,X) for j in range(y,Y)}
                kernel=list(itertools.product(range(-d,d+1),repeat=2))
                if op=="expand":
                    expected={(x+a,y+b) for x,y in src for a,b in kernel}
                else:
                    expected={(x,y) for x,y in src if all((x+a,y+b) in src for a,b in kernel)}
                t=o.construct(rects,op,d)
                actual=set()
                for x,y in itertools.product(range(26),repeat=2):
                    winding=0;px=x+.5;py=y+.5
                    for ring in t["rings"]:
                        pts=ring["points_grid"]
                        for (a,b),(c,e) in zip(pts,pts[1:]+pts[:1]):
                            if a==c and a>px:
                                winding+=1 if b<py<e else -1 if e<py<b else 0
                    if winding:
                        actual.add((x,y))
                self.assertEqual(actual,expected)
                self.assertEqual(t["area_grid_squared"],len(expected))
                self.assertEqual(t["source_area_grid_squared"],len(src))
                self.assertEqual((t["outer_count"],t["hole_count"]),(outer,holes))
                self.assertEqual(t,o.construct(list(reversed(rects)),op,d))

    def test_rectangle_area_and_boundary(self):
        rect=[[20,20,50,60]]
        for d in (1,5,10):
            self.assertEqual(o.construct(rect,"expand",d)["area_grid_squared"],(30+2*d)*(40+2*d))
            self.assertEqual(o.construct(rect,"contract",d)["area_grid_squared"],(30-2*d)*(40-2*d))
        t=o.construct([[0,0,1000,1000]],"contract",5)
        self.assertEqual(t["area_grid_squared"],990**2)
        self.assertEqual(t["rings"][0]["points_grid"],[[5,5],[995,5],[995,995],[5,995]])
        self.assertEqual(o.construct([[10,10,12,20]],"contract",1)["rings"],[])
        self.assertEqual(o.construct([[10,10,12,20]],"contract",1)["program"]["commands"],[])
        for rect,op,d in (([[0,0,10,10]],"expand",1),([[10,10,20,20]],"contract",0),
                          ([[10,10,20,20]],"expand",True),([[10,10,20,20]],"bad",1),
                          ([[10,10,12,12],[14,14,16,16]],"expand",1)):
            with self.subTest(rect=rect,op=op,d=d),self.assertRaises(ValueError): o.construct(rect,op,d)

    def test_parameter_extremes(self):
        for op,raw,units,outer,holes in o.LAYOUTS.values():
            for s,jitter in itertools.product((12,24),(-3,3)):
                rects=[[85+s*x,85+s*y,85+s*X,85+s*Y] for x,y,X,Y in raw]
                t=o.construct(rects,op,units*s+jitter)
                self.assertEqual((t["outer_count"],t["hole_count"]),(outer,holes))

    def test_corpus_replay_and_tamper(self):
        for family in o.FAMILIES:
            row=o.make(family,12001,0);q=row["input"]
            self.assertEqual(row,o.make(family,12001,0))
            self.assertEqual(row["target"],o.construct(q["rectangles_grid"],q["operation"],q["radius_grid"]))
        spec={"schema":o.REQUEST,"train_seeds":[12001,12002,12003,12004],
              "validation_seeds":[12901],"per_family_per_seed":20}
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"corpus"
            self.assertEqual(o.build(spec,out)["count"],1000)
            self.assertEqual(o.verify(out,"validation")["count"],200)
            (out/"validation.jsonl").unlink()
            self.assertEqual(o.verify(out,"train")["count"],800)
            with self.assertRaises(FileExistsError): o.build(spec,out)
            with (out/"train.jsonl").open("ab") as f: f.write(b"{}\n")
            with self.assertRaises(ValueError): o.verify(out,"train")
        with self.assertRaises(ValueError): o.config({**spec,"validation_seeds":[12001]})
