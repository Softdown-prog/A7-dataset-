import itertools
import math
from pathlib import Path
import tempfile
import unittest
from a7_dataset import geometry_vegetation as v

class VegetationTests(unittest.TestCase):
    def assert_structure(self,t):
        nodes={n["id"]:n for n in t["nodes"]}
        seen=set()
        for n in t["nodes"]:
            self.assertTrue(n["parent"] in seen if n["parent"] is not None else not seen)
            self.assertNotIn(n["id"],seen)
            seen.add(n["id"])
        self.assertEqual(len(t["edges"]),len(nodes)-1)
        self.assertEqual(t["root"],"base")
        for edge in t["edges"]:
            a,b=edge["parent"],edge["id"]
            self.assertEqual(nodes[b]["parent"],a)
            self.assertAlmostEqual(math.dist(nodes[a]["xy"],nodes[b]["xy"]),edge["length"])
            for n in (a,b):
                self.assertGreater(t["node_radii"][n],0.)
                self.assertLess(t["node_radii"][n],edge["length"]*.5)
        parts={p["id"]:p for p in t["parts"]}
        self.assertEqual(len(parts),len(t["parts"]))
        self.assertEqual(len(t["contacts"]),2*len(t["edges"])+sum(p["kind"] in ("leaf","flower_head") for p in t["parts"]))
        for contact in t["contacts"]:
            p,q=parts[contact["part"]],parts[contact["with"]]
            self.assertEqual(q["kind"],"joint")
            node=q["node_ids"][0]
            self.assertIn(node,p["node_ids"])
            self.assertEqual(contact["anchor_xy"],nodes[node]["xy"])
        for p in t["parts"]:
            c=p["program"]["commands"]
            self.assertEqual(c[0]["op"],"moveTo")
            self.assertEqual(c[-1]["op"],"closePath")
            self.assertLess(math.dist(c[0]["args"],c[-2]["args"][-2:]),1e-9)
            self.assertTrue(all(.01<=x<=.99 and math.isfinite(x) for cmd in c for x in cmd["args"]))
            if p["kind"]=="leaf":
                # At t=.2 on the upper cubic the axial coordinate equals
                # the attachment, with strictly positive transverse width.
                a=nodes[p["node_ids"][0]]["xy"]
                u=p["axis"];n=[-u[1],u[0]]
                start=c[0]["args"];args=c[1]["args"]
                pts=[start,args[:2],args[2:4],args[4:]]
                weights=(.8**3,3*.8**2*.2,3*.8*.2**2,.2**3)
                q=[sum(w*pt[j] for w,pt in zip(weights,pts)) for j in (0,1)]
                delta=[q[j]-a[j] for j in (0,1)]
                self.assertAlmostEqual(sum(delta[j]*u[j] for j in (0,1)),0.)
                self.assertGreater(sum(delta[j]*n[j] for j in (0,1)),0.)

    def test_all_families_and_replay(self):
        for family in v.FAMILIES:
            for i in range(5):
                row=v.make(family,8001,i)
                self.assertEqual(row,v.make(family,8001,i))
                self.assertEqual(row["target"],v.construct(family,row["input"]["parameters"]))
                self.assert_structure(row["target"])
        self.assertEqual(len(v.FAMILIES),10)

    def test_all_parameter_corners(self):
        for values in itertools.product(*v.RANGES.values()):
            params=dict(zip(v.RANGES,values))
            for family in v.FAMILIES:
                self.assert_structure(v.construct(family,params))

    def test_reject_bad_requests(self):
        params=v.make("palm",8001,0)["input"]["parameters"]
        for bad in ({**params,"height":0}, {**params,"spread":float("nan")},
                    {**params,"lean":True}, {**params,"extra":1}):
            with self.assertRaises(ValueError): v.construct("palm",bad)
        with self.assertRaises(ValueError): v.construct("unknown",params)

    def test_full_corpus_and_split_isolation(self):
        spec={"schema":v.REQUEST,"train_seeds":[8001,8002,8003,8004],
              "validation_seeds":[9801],"per_family_per_seed":20}
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"corpus"
            meta=v.build(spec,root)
            self.assertEqual(meta["count"],1000)
            self.assertEqual(v.verify(root,"validation")["count"],200)
            (root/"validation.jsonl").unlink()
            self.assertEqual(v.verify(root,"train")["count"],800)
            with self.assertRaises(FileExistsError): v.build(spec,root)
            with (root/"train.jsonl").open("ab") as f: f.write(b"{}\n")
            with self.assertRaises(ValueError): v.verify(root,"train")
        with self.assertRaises(ValueError): v.config({**spec,"validation_seeds":[8001]})
