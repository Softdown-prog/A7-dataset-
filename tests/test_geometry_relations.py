import tempfile
import unittest
from pathlib import Path
from a7_dataset import geometry_relations as r

class RelationTests(unittest.TestCase):
    def test_segment_cases(self):
        self.assertEqual(r.segment_relation([[0,0],[3,3]],[[0,2],[3,0]])["points_rational"],[[[6,5],[6,5]]])
        self.assertEqual(r.segment_relation([[0,0],[2,0]],[[2,0],[3,0]])["kind"],"point")
        self.assertEqual(r.segment_relation([[0,0],[2,0]],[[3,0],[4,0]])["kind"],"collinear_disjoint")
        self.assertEqual(r.segment_relation([[0,0],[2,0]],[[1,0],[3,0]])["kind"],"overlap")
    def test_circle_cases(self):
        a={"center":[0,0],"radius":5}
        for center,radius,kind in (([10,0],5,"tangent"),([3,0],2,"tangent"),
                                   ([0,0],5,"coincident"),([0,0],2,"contained"),
                                   ([6,0],5,"cross"),([11,0],5,"disjoint")):
            self.assertEqual(r.circle_relation(a,{"center":center,"radius":radius})["kind"],kind)
    def test_region_truth(self):
        a=[0,0,4,4];b=[1,1,3,3]
        for op,expected in (("union",16),("intersection",4),("difference",12),("xor",12)):
            cells=r.region(op,a,b)
            self.assertEqual(sum(map(r.rect_area,cells)),expected)
            for x in range(5):
                for y in range(5):
                    self.assertEqual(any(r.contains(c,x+.5,y+.5) for c in cells),
                                     r.membership(op,r.contains(a,x+.5,y+.5),r.contains(b,x+.5,y+.5)))
        self.assertEqual(r.region("intersection",[0,0,1,1],[1,0,2,1]),[])
        self.assertEqual(r.region("difference",a,a),[])
    def test_batch(self):
        spec={"schema":r.REQUEST,"train_seeds":[3001,3002,3003,3004],
              "validation_seeds":[9301],"per_family_per_seed":20}
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"corpus";m=r.build(spec,out)
            self.assertEqual(m["count"],1000)
            self.assertEqual(r.verify(out,"validation")["count"],200)
            (out/"validation.jsonl").unlink()
            self.assertEqual(r.verify(out,"train")["count"],800)
            p=out/"train.jsonl";p.write_bytes(p.read_bytes().replace(b'"segment_relation"',b'"broken"',1))
            with self.assertRaises(ValueError):r.verify(out,"train")
        with self.assertRaises(ValueError):
            r.config({**spec,"validation_seeds":[3001]})
