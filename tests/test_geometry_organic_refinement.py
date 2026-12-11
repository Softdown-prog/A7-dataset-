import math
import unittest
from a7_dataset import geometry_organic_branches as b
from a7_dataset import geometry_organic_refinement as r
from a7_dataset.geometry_contours import tube

class OrganicBranchTests(unittest.TestCase):
    def test_curved_path_preserves_caps_and_endpoint_tangents(self):
        a=[.2,.4];z=[.8,.4];ra=.04;rb=.02
        before=tube(a,z,ra,rb)["commands"]
        after=b.curved_tube(a,z,ra,rb,.1,1.1)["commands"]
        self.assertEqual(after[0],before[0])
        self.assertEqual(after[3:5],before[2:4])
        self.assertEqual(after[7:],before[5:])
        self.assertEqual(after[2]["args"][-2:],before[1]["args"][-2:])
        self.assertEqual(after[6]["args"][-2:],before[4]["args"][-2:])
        self.assertAlmostEqual(after[1]["args"][-2],.5)
        self.assertAlmostEqual(after[1]["args"][-1],.4+.06+.033)
        # Check endpoint tangent continuity across all cubic joins.
        start=after[0]["args"]
        segments=[]
        for op in after[1:-1]:
            c1,c2,end=op["args"][:2],op["args"][2:4],op["args"][4:]
            segments.append(([c1[i]-start[i] for i in (0,1)],
                             [end[i]-c2[i] for i in (0,1)]))
            start=end
        for left,right in zip(segments,segments[1:]+segments[:1]):
            u,v=left[1],right[0]
            self.assertAlmostEqual(u[0]*v[1]-u[1]*v[0],0,places=12)
            self.assertGreater(u[0]*v[0]+u[1]*v[1],0)

    def test_rejects_bad_parameters(self):
        for bend,width in ((.16,1),(.1,1.16),(float("nan"),1),(.1,True)):
            with self.assertRaises(ValueError):
                b.curved_tube([.2,.4],[.8,.4],.04,.02,bend,width)

    def test_paired_candidates(self):
        for domain,families in r.FAMILIES.items():
            for family in families:
                for index in (0,7,19):
                    with self.subTest(domain=domain,family=family,index=index):
                        group=r.TRAIN_GROUPS[domain][0]
                        out=r.compare(domain,family,group,index)
                        self.assertEqual(out,r.compare(domain,family,group,index))
                        q=out["candidate"]["input"]
                        t=out["candidate"]["target"];old=out["baseline"]["target"]
                        self.assertEqual(t,r.construct(domain,q["baseline_input"],q["edits"]))
                        self.assertFalse(out["candidate"]["training_approved"])
                        new=t["geometry"];names=set(t["edited_parts"])
                        fields=("rest_parts","posed_parts") if domain=="monster" else ("parts",)
                        for field in fields:
                            for prev,cur in zip(old[field],new[field]):
                                self.assertEqual(prev["id"],cur["id"])
                                if cur["id"] in names:
                                    self.assertNotEqual(prev["program"],cur["program"])
                                    self.assertEqual(len(cur["program"]["commands"]),
                                                     len(prev["program"]["commands"])+2)
                                else:
                                    self.assertEqual(prev,cur)
                        keys=("skeleton","joint_radii","posed_contacts") if domain=="monster" else ("nodes","edges","node_radii","contacts")
                        for k in keys:
                            self.assertEqual(old[k],new[k])
        with self.assertRaises(ValueError): r.compare("monster","hydra",9701,0)
        with self.assertRaises(ValueError): r.compare("vegetation","willow",9801,0)
