import itertools
from pathlib import Path
import tempfile
import unittest
from a7_dataset import geometry_union_contours as u

class UnionTests(unittest.TestCase):
    def assert_exact(self,rectangles):
        t=u.construct(rectangles)
        # Independent point-in-polygon check at all unit cell centers of
        # these small test operands; compares occupancy, not just total area.
        area=0
        for x,y in itertools.product(range(10),repeat=2):
            px,py=x+.5,y+.5
            expected=any(a<px<c and b<py<d for a,b,c,d in rectangles)
            winding=0
            for ring in t["rings"]:
                pts=ring["points_grid"]
                for (a,b),(c,d) in zip(pts,pts[1:]+pts[:1]):
                    if a==c and a>px:
                        winding+=(1 if b<py<d else -1 if d<py<b else 0)
            self.assertEqual(winding!=0,expected)
            area+=expected
        self.assertEqual(t["area_grid_squared"],area)
        for r in t["rings"]:
            pts=r["points_grid"]
            self.assertEqual(pts[0],min(pts))
            self.assertEqual(len(pts),len(set(map(tuple,pts))))
            for a,b,c in zip(pts[-1:]+pts[:-1],pts,pts[1:]+pts[:1]):
                self.assertNotEqual((b[0]-a[0])*(c[1]-b[1]),(b[1]-a[1])*(c[0]-b[0]))
        return t

    def test_reference_topologies(self):
        for name,(raw,outer,holes) in u.LAYOUTS.items():
            with self.subTest(name=name):
                t=self.assert_exact(raw)
                self.assertEqual((t["outer_count"],t["hole_count"]),(outer,holes))
                self.assertEqual(t,u.construct(list(reversed(raw))))
        t=self.assert_exact([[0,0,3,3],[0,0,3,3]])
        self.assertEqual(t["rings"][0]["points_grid"],[[0,0],[3,0],[3,3],[0,3]])
        self.assertEqual(t["rings"][0]["perimeter_grid"],12)

    def test_adjacent_and_overlapping(self):
        t=self.assert_exact([[0,0,2,2],[2,0,4,2]])
        self.assertEqual(t["rings"][0]["points_grid"],[[0,0],[4,0],[4,2],[0,2]])
        t=self.assert_exact([[0,0,3,3],[2,2,5,5]])
        self.assertEqual(t["area_grid_squared"],17)
        self.assertEqual(len(t["rings"][0]["points_grid"]),8)

    def test_pinches_and_invalid(self):
        for raw in ([],[[0,0,1,1],[1,1,2,2]],[[0,0,0,1]],[[0,0,1001,3]],
                    [[0,0,True,3]],[[0,0,1,1]]*33):
            with self.subTest(raw=raw),self.assertRaises(ValueError): u.construct(raw)

    def test_replay_and_corpus(self):
        for family in u.FAMILIES:
            row=u.make(family,11001,0)
            self.assertEqual(row,u.make(family,11001,0))
            self.assertEqual(row["target"],u.construct(row["input"]["rectangles_grid"]))
        spec={"schema":u.REQUEST,"train_seeds":[11001,11002,11003,11004],
              "validation_seeds":[11901],"per_family_per_seed":20}
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"corpus"
            self.assertEqual(u.build(spec,out)["count"],1000)
            self.assertEqual(u.verify(out,"validation")["count"],200)
            (out/"validation.jsonl").unlink()
            self.assertEqual(u.verify(out,"train")["count"],800)
            with self.assertRaises(FileExistsError): u.build(spec,out)
            with (out/"train.jsonl").open("ab") as f: f.write(b"{}\n")
            with self.assertRaises(ValueError): u.verify(out,"train")
        with self.assertRaises(ValueError): u.config({**spec,"validation_seeds":[11001]})
