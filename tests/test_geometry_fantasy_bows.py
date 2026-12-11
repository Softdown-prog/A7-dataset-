from pathlib import Path
import tempfile
import unittest
from a7_dataset import geometry_fantasy_bows as b

class FantasyBowTests(unittest.TestCase):
    def test_known_shape(self):
        controls=[[300000,500000],[200000,400000],[250000,300000],[500000,200000]]
        t=b.construct(controls,40000)
        self.assertEqual(t["area_grid_squared"],600000*40000)
        self.assertEqual(t["anchors_grid"]["grip"],[320000,500000])
        self.assertEqual(t["anchors_grid"]["upper_tip"],[540000,200000])
        self.assertEqual(t["anchors_grid"]["lower_tip"],[540000,800000])
        self.assertEqual(t["outline"]["commands"][-1]["op"],"closePath")
        self.assertEqual(t["string"]["commands"],[
            {"op":"moveTo","args":[.54,.2]},{"op":"lineTo","args":[.54,.8]}])

    def test_profiles_and_replay(self):
        self.assertEqual(len(b.FAMILIES),11)
        for family in b.FAMILIES:
            for index in range(10):
                row=b.make(family,16001,index);q=row["input"];t=row["target"]
                self.assertEqual(row,b.make(family,16001,index))
                self.assertEqual(t,b.construct(q["upper_controls_grid"],q["ribbon_width_grid"]))
                cy=t["mirror_axis_y_grid"]
                for side in ("outer","inner"):
                    for p,s in zip(t["upper_"+side+"_grid"],t["lower_"+side+"_grid"]):
                        self.assertEqual(s,[p[0],2*cy-p[1]])
                # Independently sample the actual ribbon and test clearance.
                outer=t["upper_outer_grid"];inner=t["upper_inner_grid"]
                for j in range(100):
                    u=j/100
                    weights=[(1-u)**3,3*u*(1-u)**2,3*u*u*(1-u),u**3]
                    x=sum(p[0]*w for p,w in zip(outer,weights))
                    y=sum(p[0]*w for p,w in zip(inner,weights))
                    self.assertAlmostEqual(y-x,q["ribbon_width_grid"],places=6)
                    self.assertLess(y,t["anchors_grid"]["upper_tip"][0])

    def test_reject_invalid(self):
        p=[[300000,500000],[200000,400000],[250000,300000],[500000,200000]]
        for points,w in ((p,0),(p,40001),(p,True),
                         (p[:3],40000),([p[0],[200000,390000],*p[2:]],40000),
                         ([p[0],p[1],[600000,300000],p[3]],40000)):
            with self.assertRaises(ValueError): b.construct(points,w)

    def test_corpus(self):
        spec={"schema":b.REQUEST,"train_seeds":[16001,16002,16003,16004],
              "validation_seeds":[16901],"per_family_per_seed":20}
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"corpus"
            self.assertEqual(b.build(spec,out)["count"],1100)
            self.assertEqual(b.verify(out,"validation")["count"],220)
            (out/"validation.jsonl").unlink()
            self.assertEqual(b.verify(out,"train")["count"],880)
            with self.assertRaises(FileExistsError): b.build(spec,out)
            with (out/"train.jsonl").open("ab") as f: f.write(b"{}\n")
            with self.assertRaises(ValueError): b.verify(out,"train")
        with self.assertRaises(ValueError): b.config({**spec,"validation_seeds":[16001]})
