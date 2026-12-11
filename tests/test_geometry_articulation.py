import math
import tempfile
import unittest
from pathlib import Path
from a7_dataset import geometry_articulation as a

class ArticulationTests(unittest.TestCase):
    def test_families_and_invariants(self):
        for family in a.FAMILIES:
            for i in range(10):
                row=a.make(family,6001,i)
                self.assertEqual(row,a.make(family,6001,i))
                self.assertNotEqual(row["sample_id"],a.make(family,6001,i+1)["sample_id"])
                t=row["target"]; r=t["rest_joints_xy"]; p=t["posed_joints_xy"]
                self.assertEqual(r["root"],p["root"])
                self.assertEqual(len(t["bones"]),len(p)-1)
                self.assertEqual(set(r),set(p))
                known={"root"}; angles={"root":0.}
                for b in t["bones"]:
                    j=b["id"]; parent=b["parent"]
                    self.assertIn(parent,known); self.assertNotIn(j,known); known.add(j)
                    for xy in (r,p):
                        self.assertAlmostEqual(math.dist(xy[parent],xy[j]),b["length"],places=9)
                        self.assertTrue(all(.01<=v<=.99 for v in xy[j]))
                    theta=angles[parent]+b["pose_local_angle"]; angles[j]=theta
                    self.assertAlmostEqual(p[j][0]-p[parent][0],b["length"]*math.cos(theta))
                    self.assertAlmostEqual(p[j][1]-p[parent][1],b["length"]*math.sin(theta))
                    self.assertAlmostEqual(b["pose_local_angle"]-b["rest_local_angle"],
                                           row["input"]["joint_delta_rad"][j])
                self.assertEqual(len(t["pose_program"]["commands"]),2*len(t["bones"]))
    def test_zero_pose_and_bad_request(self):
        row=a.make("hydra",6001,0); s=row["input"]
        args=(s["family"],s["scale"],s["bone_length_multipliers"])
        pose={j:0. for j in s["joint_delta_rad"]}
        t=a.construct(*args,pose)
        for j,p in t["posed_joints_xy"].items():
            self.assertLess(math.dist(p,t["rest_joints_xy"][j]),1e-9)
        j=next(iter(pose)); pose[j]=.19
        with self.assertRaises(ValueError): a.construct(*args,pose)
        pose[j]=float("nan")
        with self.assertRaises(ValueError): a.construct(*args,pose)
        del pose[j]
        with self.assertRaises(ValueError): a.construct(*args,pose)
    def test_corpus_and_tamper(self):
        spec={"schema":a.REQUEST,"train_seeds":[6001,6002,6003,6004],
              "validation_seeds":[9601],"per_family_per_seed":20}
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"corpus"; m=a.build(spec,out)
            self.assertEqual(m["count"],1000)
            self.assertEqual(a.verify(out,"validation")["count"],200)
            (out/"validation.jsonl").unlink()
            self.assertEqual(a.verify(out,"train")["count"],800)
            with self.assertRaises(FileExistsError): a.build(spec,out)
            with (out/"train.jsonl").open("ab") as f: f.write(b"{}\n")
            with self.assertRaises(ValueError): a.verify(out,"train")
        with self.assertRaises(ValueError):
            a.config({**spec,"validation_seeds":[6001]})
