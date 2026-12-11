import math
import unittest
from a7_dataset import geometry_organic_details as d

class OrganicDetailTests(unittest.TestCase):
    def test_ellipse_and_eye_control_hull(self):
        for angle in (0.,.7,1.57,3.14):
            axis=[math.cos(angle),math.sin(angle)];n=[-axis[1],axis[0]]
            anchor=[.5,.5];r=.03
            for scale in (.3,1.2):
                for aspect in (1.5,2.):
                    for sign in (-1,1):
                        head,muzzle,eye=d.head_parts(anchor,axis,r,scale,aspect,sign,"fixture")
                        for p in (head,muzzle,eye):
                            cmds=p["program"]["commands"]
                            self.assertEqual(len(cmds),6)
                            self.assertLess(math.dist(cmds[0]["args"],cmds[-2]["args"][-2:]),1e-9)
                        for cmd in eye["program"]["commands"]:
                            a=cmd["args"]
                            for i in range(0,len(a),2):
                                v=[a[i]-anchor[0],a[i+1]-anchor[1]]
                                x=sum(a*b for a,b in zip(v,axis))/(r*scale*aspect)
                                y=sum(a*b for a,b in zip(v,n))/(r*scale*1.2)
                                self.assertLess(abs(x)+abs(y),1)
                        self.assertEqual(muzzle["parent"],head["id"])
                        self.assertEqual(eye["parent"],head["id"])

    def test_paired_refinements(self):
        for domain,families in d.FAMILIES.items():
            seed=d.v2.TRAIN_GROUPS[domain][0]
            for family in families:
                for index in (0,7,19):
                    with self.subTest(domain=domain,family=family,index=index):
                        result=d.compare(domain,family,seed,index)
                        self.assertEqual(result,d.compare(domain,family,seed,index))
                        c=result["candidate"];q=c["input"];t=c["target"]
                        self.assertEqual(t,d.construct(domain,q["baseline_input"],q["branch_edits"],q["detail_params"]))
                        self.assertFalse(c["training_approved"]);self.assertFalse(c["art_approved"])
                        old=result["previous_candidate"]["target"]["geometry"]
                        new=t["geometry"]
                        for field,ids in t["added_part_ids"].items():
                            self.assertEqual(new[field][:len(old[field])],old[field])
                            added=new[field][len(old[field]):]
                            self.assertEqual([p["id"] for p in added],ids)
                            self.assertEqual(len(ids),len(set(ids)))
                            if domain=="monster":
                                self.assertEqual(len(ids),9 if family=="hydra" else 3)
                            else:
                                count=sum(p["kind"]=="leaf" for p in old[field])
                                self.assertEqual(len(ids),count*(3 if family=="willow" else 2))
                            for p in added:
                                self.assertIn(p["parent"],{v["id"] for v in new[field]})
                                if domain=="vegetation":
                                    self.assertEqual(p["anchor_xy"],next(n["xy"] for n in old["nodes"] if "joint:"+n["id"]==p["parent"]))
                        for k in old:
                            if k not in t["added_part_ids"]:
                                self.assertEqual(old[k],new[k])

    def test_rejections(self):
        with self.assertRaises(ValueError): d.compare("monster","hydra",9701,0)
        with self.assertRaises(ValueError): d.compare("vegetation","willow",9801,0)
        with self.assertRaises(ValueError): d.ellipse([.5,.5],[1,0],0,.03)
        with self.assertRaises(ValueError): d.ellipse([.5,.5],[2,0],.03,.03)
        with self.assertRaises(ValueError): d.ellipse([.99,.5],[1,0],.03,.03)
