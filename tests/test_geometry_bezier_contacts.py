from fractions import Fraction
import tempfile
import unittest
from pathlib import Path
from a7_dataset import geometry_bezier_contacts as c

class ContactTests(unittest.TestCase):
    def pair(self,delta):
        a=[[100000+i*100000,500000] for i in range(len(delta))]
        b=[[p[0],p[1]-d] for p,d in zip(a,delta)]
        return a,b

    def test_known_contacts(self):
        for delta,expected in (([-8,0,8],[(Fraction(1,2),1,"crossing")]),
                               ([4,-4,4],[(Fraction(1,2),2,"tangent")]),
                               ([-8,8,-8,8],[(Fraction(1,2),3,"crossing")]),
                               ([0,4,8],[(Fraction(0),1,"endpoint")]),
                               ([8,4,0],[(Fraction(1),1,"endpoint")])):
            a,b=self.pair(delta)
            result=c.construct(a,b)
            self.assertEqual([(Fraction(*p["t"]),p["multiplicity"],p["kind"])
                              for p in result["contacts"]],expected)
            self.assertEqual(result["contacts"],c.construct(b,a)["contacts"])
        self.assertEqual(c.construct(*self.pair([0,0,0]))["relation"],"coincident")
        self.assertEqual(c.construct(*self.pair([3,1,3]))["relation"],"disjoint")

    def test_outside_domain_and_sturm(self):
        # Root 1/3 cannot be expressed on the 1/16 parameter lattice.
        with self.assertRaises(ValueError): c.construct(*self.pair([-2,1,4]))
        # Irrational interior roots; repeated rational root outside lattice.
        for delta in ([1,-3,1],[1,-2,4]):
            with self.assertRaises(ValueError): c.construct(*self.pair(delta))
        # One lattice root and one unsupported double root must reject
        # the entire request, rather than return an incomplete point list.
        with self.assertRaises(ValueError):
            c.construct(*self.pair([-3,5,-8,12]))
        # An additional root outside the parameter interval is irrelevant.
        result=c.construct(*self.pair([-2,-1,4]))
        self.assertEqual([Fraction(*p["t"]) for p in result["contacts"]],[Fraction(1,2)])
        a,b=self.pair([-8,0,8]);b[1][0]+=1
        with self.assertRaises(ValueError): c.construct(a,b)
        self.assertEqual(c.interior_root_count([1,-6,9]),1)
        self.assertEqual(c.interior_root_count([1,0,1]),0)
        self.assertEqual(c.interior_root_count([1,-8,8]),2)

    def test_families_and_replay(self):
        self.assertEqual(len(c.FAMILIES),10)
        for family in c.FAMILIES:
            for index in range(20):
                row=c.make(family,13001,index);q=row["input"]
                self.assertEqual(row,c.make(family,13001,index))
                self.assertEqual(row["target"],c.construct(q["a_control_grid"],q["b_control_grid"]))
                for p in row["target"]["contacts"]:
                    t=Fraction(*p["t"])
                    self.assertEqual(c.evaluate(q["a_control_grid"],t),c.evaluate(q["b_control_grid"],t))
                    self.assertEqual(c.evaluate(q["a_control_grid"],t),[Fraction(*v) for v in p["point_grid_rational"]])

    def test_corpus_and_split(self):
        spec={"schema":c.REQUEST,"train_seeds":[13001,13002,13003,13004],
              "validation_seeds":[13901],"per_family_per_seed":20}
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"corpus"
            self.assertEqual(c.build(spec,out)["count"],1000)
            self.assertEqual(c.verify(out,"validation")["count"],200)
            (out/"validation.jsonl").unlink()
            self.assertEqual(c.verify(out,"train")["count"],800)
            with self.assertRaises(FileExistsError): c.build(spec,out)
            with (out/"train.jsonl").open("ab") as f: f.write(b"{}\n")
            with self.assertRaises(ValueError): c.verify(out,"train")
        with self.assertRaises(ValueError): c.config({**spec,"validation_seeds":[13001]})
