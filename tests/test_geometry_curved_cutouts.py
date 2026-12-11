from fractions import Fraction
import math
from pathlib import Path
import tempfile
import unittest
from a7_dataset import geometry_curved_cutouts as c

class CutoutTests(unittest.TestCase):
    HOST=[0,0,100,100]
    HOLE={"upper":[[20,50],[30,40],[40,50]],
          "lower":[[20,50],[30,60],[40,50]]}
    TOP={"upper":[[50,0],[60,0],[70,0]],
         "lower":[[50,0],[60,15],[70,0]]}
    BOTTOM={"upper":[[75,100],[80,85],[85,85],[90,100]],
            "lower":[[75,100],[80,100],[85,100],[90,100]]}

    def check_program(self,t):
        # Independent numerical Green's theorem check of actual Canvas paths.
        # This is only a test oracle; generation keeps exact Bezier curves.
        commands=t["program"]["commands"]
        cursor=0
        for ring in t["rings"]:
            self.assertEqual(cursor,ring["command_start"])
            ops=commands[cursor:cursor+ring["command_count"]]
            cursor+=len(ops)
            self.assertEqual(ops[0]["op"],"moveTo")
            self.assertEqual(ops[-1]["op"],"closePath")
            points=[ops[0]["args"]]
            for op in ops[1:-1]:
                if op["op"]=="lineTo":
                    points.append(op["args"])
                else:
                    degree=2 if op["op"]=="quadraticCurveTo" else 3
                    args=op["args"]
                    self.assertEqual(len(args),2*degree)
                    controls=[points[-1]]+[args[i:i+2] for i in range(0,len(args),2)]
                    for i in range(1,1001):
                        u=i/1000
                        points.append([sum(math.comb(degree,j)*u**j*(1-u)**(degree-j)*p[k]
                                           for j,p in enumerate(controls)) for k in (0,1)])
            area=sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(points,points[1:]+points[:1]))/2
            exact=float(Fraction(*ring["signed_area_grid_rational"]))/c.GRID**2
            self.assertAlmostEqual(area,exact,delta=1e-6)
            self.assertTrue(area>0 if ring["role"]=="outer" else area<0)
        self.assertEqual(cursor,len(commands))

    def test_exact_areas_and_order(self):
        target=c.construct(self.HOST,[self.HOLE,self.TOP,self.BOTTOM])
        self.assertEqual(target["hole_count"],1)
        self.assertEqual(target["notch_count"],2)
        removed=Fraction(400,3)+100+Fraction(450,4)
        self.assertEqual(Fraction(*target["removed_area_grid_rational"]),removed)
        self.assertEqual(Fraction(*target["remaining_area_grid_rational"]),10000-removed)
        self.assertEqual(target,c.construct(self.HOST,[self.BOTTOM,self.TOP,self.HOLE]))
        self.check_program(target)

    def test_rejections(self):
        invalid=[[],[self.HOLE,self.HOLE],
                 [{"upper":[[20,50],[30,60],[40,50]],"lower":[[20,50],[30,40],[40,50]]}],
                 [{"upper":[[20,50],[31,40],[40,50]],"lower":self.HOLE["lower"]}],
                 [{"upper":[[20,50],[30,0],[40,50]],"lower":self.HOLE["lower"]}],
                 [{"upper":[[0,50],[10,40],[20,50]],"lower":[[0,50],[10,60],[20,50]]}]]
        for cutters in invalid:
            with self.subTest(cutters=cutters),self.assertRaises(ValueError):
                c.construct(self.HOST,cutters)
        with self.assertRaises(ValueError): c.construct([0,0,0,100],[self.HOLE])

    def test_generated_layouts(self):
        self.assertEqual(len(c.FAMILIES),10)
        for family in c.FAMILIES:
            for i in range(4):
                row=c.make(family,14001,i)
                self.assertEqual(row,c.make(family,14001,i))
                q=row["input"]
                self.assertEqual(row["target"],c.construct(q["host_rect_grid"],q["cutters_grid"]))
                self.check_program(row["target"])

    def test_corpus_replay_and_tamper(self):
        spec={"schema":c.REQUEST,"train_seeds":[14001,14002,14003,14004],
              "validation_seeds":[14901],"per_family_per_seed":20}
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"corpus"
            self.assertEqual(c.build(spec,out)["count"],1000)
            self.assertEqual(c.verify(out,"validation")["count"],200)
            (out/"validation.jsonl").unlink()
            self.assertEqual(c.verify(out,"train")["count"],800)
            with self.assertRaises(FileExistsError): c.build(spec,out)
            with (out/"train.jsonl").open("ab") as f: f.write(b"{}\n")
            with self.assertRaises(ValueError): c.verify(out,"train")
        with self.assertRaises(ValueError): c.config({**spec,"validation_seeds":[14001]})
