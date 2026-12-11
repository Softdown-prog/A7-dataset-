import math
import tempfile
import unittest
from pathlib import Path
from a7_dataset import geometry_contours as c

class ContourTests(unittest.TestCase):
    def test_tube_geometry(self):
        for a,b in (([.3,.4],[.7,.4]),([.5,.2],[.5,.8]),([.7,.7],[.3,.3])):
            p=c.tube(a,b,.04,.06)["commands"]
            self.assertEqual(len(p),8)
            self.assertEqual(p[0]["args"],p[-2]["args"][-2:])
            for i,cur in enumerate(p[1:-1]):
                nxt=p[1+(i+1)%6]
                e=cur["args"][-2:]
                incoming=[e[k]-cur["args"][k+2] for k in range(2)]
                outgoing=[nxt["args"][k]-e[k] for k in range(2)]
                self.assertAlmostEqual(incoming[0]*outgoing[1]-incoming[1]*outgoing[0],0)
                self.assertGreater(sum(x*y for x,y in zip(incoming,outgoing)),0)
        with self.assertRaises(ValueError): c.tube([.5,.5],[.5,.5],.01,.01)
        with self.assertRaises(ValueError): c.tube([.5,.5],[.6,.5],.06,.01)

    def test_families(self):
        for family in c.FAMILIES:
            for i in range(5):
                row=c.make(family,7001,i)
                self.assertEqual(row,c.make(family,7001,i))
                t=row["target"];s=t["skeleton"];p=s["posed_joints_xy"];r=s["rest_joints_xy"]
                self.assertEqual(len(t["posed_contacts"]),2*len(s["bones"]))
                self.assertEqual(len(t["posed_parts"]),len(s["bones"])+len(p))
                self.assertEqual([q["id"] for q in t["rest_parts"]],[q["id"] for q in t["posed_parts"]])
                for b in s["bones"]:
                    for xy in (r,p):
                        self.assertAlmostEqual(math.dist(xy[b["id"]],xy[b["parent"]]),b["length"])
                    for j in (b["id"],b["parent"]):
                        self.assertGreater(t["joint_radii"][j],0)
                        self.assertLess(t["joint_radii"][j],b["length"]*.5)
                for contact in t["posed_contacts"]:
                    self.assertEqual(contact["anchor_xy"],p[contact["joint"].split(":",1)[1]])
                for q in t["rest_parts"]+t["posed_parts"]:
                    cmds=q["program"]["commands"]
                    self.assertLess(math.dist(cmds[0]["args"],cmds[-2]["args"][-2:]),1e-9)
                    self.assertTrue(all(.01<=v<=.99 for cmd in cmds for v in cmd["args"]))

    def test_zero_pose_and_width_rejection(self):
        s=c.make("hydra",7001,0)["input"]
        args=(s["family"],s["scale"],s["bone_length_multipliers"],
              {j:0. for j in s["joint_delta_rad"]})
        t=c.construct(*args,s["joint_width_multipliers"])
        for a,b in zip(t["rest_parts"],t["posed_parts"]):
            for x,y in zip(a["program"]["commands"],b["program"]["commands"]):
                self.assertEqual(x["op"],y["op"])
                for u,v in zip(x["args"],y["args"]): self.assertAlmostEqual(u,v)
        with self.assertRaises(ValueError):
            c.construct(*args,{**s["joint_width_multipliers"],"root":0})

    def test_corpus_and_tamper(self):
        spec={"schema":c.REQUEST,"train_seeds":[7001,7002,7003,7004],
              "validation_seeds":[9701],"per_family_per_seed":20}
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"corpus"
            self.assertEqual(c.build(spec,out)["count"],1000)
            self.assertEqual(c.verify(out,"validation")["count"],200)
            (out/"validation.jsonl").unlink()
            self.assertEqual(c.verify(out,"train")["count"],800)
            with self.assertRaises(FileExistsError): c.build(spec,out)
            with (out/"train.jsonl").open("ab") as f: f.write(b"{}\n")
            with self.assertRaises(ValueError): c.verify(out,"train")
        with self.assertRaises(ValueError):
            c.config({**spec,"validation_seeds":[7001]})
