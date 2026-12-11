from fractions import Fraction
from pathlib import Path
import tempfile
import unittest
from a7_dataset import geometry_smoothing as s

class SmoothTests(unittest.TestCase):
    def test_square_exact_area(self):
        p=[[0,0],[16,0],[16,16],[0,16]]
        t=s.construct(p,[4,4,4,4])
        self.assertEqual(Fraction(*t["result_area_grid_rational"]),256-Fraction(64,6))
        self.assertEqual(t["rounded_count"],4)
        self.assertEqual(t["corners"][0]["entry_grid_rational"],[[0,1],[4,1]])
        self.assertEqual(t["corners"][0]["exit_grid_rational"],[[4,1],[0,1]])
        sharp=s.construct(p,[0,0,0,0])
        self.assertEqual(sharp["result_area_grid_rational"],[256,1])
        self.assertEqual(sharp["sharp_count"],4)
        self.assertNotIn("quadraticCurveTo",[c["op"] for c in sharp["program"]["commands"]])

    def test_concave_corner(self):
        p=[[0,0],[32,0],[32,16],[16,16],[16,32],[0,32]]
        t=s.construct(p,[0,0,0,4,0,0])
        self.assertEqual(Fraction(*t["result_area_grid_rational"]),768+Fraction(16,6))
        self.assertEqual(t["rounded_count"],1)
        self.assertEqual(t["sharp_count"],5)

    def test_rejections(self):
        for p,f in (([[0,0],[10,10],[0,10],[10,0]],[1]*4),
                    ([[0,0],[0,10],[10,10],[10,0]],[1]*4),
                    ([[0,0],[5,0],[10,0],[10,10],[0,10]],[1]*5),
                    ([[0,0],[10,0],[0,10]],[5,1,1]),
                    ([[0,0],[10,0],[0,10]],[True,1,1])):
            with self.assertRaises(ValueError): s.construct(p,f)

    def test_generated_geometry_and_tangency(self):
        for family in s.FAMILIES:
            for i in range(5):
                row=s.make(family,15001,i);q=row["input"];t=row["target"]
                self.assertEqual(row,s.make(family,15001,i))
                self.assertEqual(t,s.construct(q["vertices_grid"],q["trim_sixteenths"]))
                pts=q["vertices_grid"]
                for c in t["corners"]:
                    j=c["vertex_index"];p=pts[j]
                    a=[Fraction(*v) for v in c["entry_grid_rational"]]
                    b=[Fraction(*v) for v in c["exit_grid_rational"]]
                    if c["kind"]=="sharp":
                        self.assertEqual(a,p);self.assertEqual(b,p)
                    else:
                        self.assertEqual(s.orient(pts[j-1],a,p),0)
                        self.assertEqual(s.orient(p,b,pts[(j+1)%len(pts)]),0)
                        self.assertNotEqual(a,p);self.assertNotEqual(b,p)
                # Independent integration of actual normalized Canvas commands.
                ops=t["program"]["commands"]
                prev=[Fraction(str(v)) for v in ops[0]["args"]];first=prev[:];area=Fraction(0)
                def cross(a,b): return a[0]*b[1]-a[1]*b[0]
                for op in ops[1:]:
                    args=[Fraction(str(v)) for v in op["args"]]
                    if op["op"]=="closePath":
                        area+=cross(prev,first)/2
                    elif op["op"]=="lineTo":
                        area+=cross(prev,args)/2;prev=args
                    else:
                        control,end=args[:2],args[2:]
                        area+=(2*cross(prev,control)+2*cross(control,end)+cross(prev,end))/6
                        prev=end
                self.assertAlmostEqual(float(area),float(Fraction(*t["result_area_grid_rational"]))/s.GRID**2,places=12)

    def test_corpus(self):
        spec={"schema":s.REQUEST,"train_seeds":[15001,15002,15003,15004],
              "validation_seeds":[15901],"per_family_per_seed":20}
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"corpus"
            self.assertEqual(s.build(spec,out)["count"],1000)
            self.assertEqual(s.verify(out,"validation")["count"],200)
            (out/"validation.jsonl").unlink()
            self.assertEqual(s.verify(out,"train")["count"],800)
            with self.assertRaises(FileExistsError): s.build(spec,out)
            with (out/"train.jsonl").open("ab") as f: f.write(b"{}\n")
            with self.assertRaises(ValueError): s.verify(out,"train")
        with self.assertRaises(ValueError): s.config({**spec,"validation_seeds":[15001]})
