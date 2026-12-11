import math
import unittest
from xml.etree import ElementTree as ET
from a7_dataset import geometry_organic_silhouettes as s
from a7_dataset import geometry_organic_preview as preview

class OrganicSilhouetteTests(unittest.TestCase):
    def test_taper_and_root(self):
        for angle in (0,.7,1.57,3.14):
            axis=[math.cos(angle),math.sin(angle)]
            p=s.tapered_tip([.5,.5],axis,.08,.015,.02)
            cmds=p["commands"]
            self.assertEqual(len(cmds),5)
            self.assertLess(math.dist(cmds[0]["args"],cmds[-2]["args"][-2:]),1e-9)
            self.assertAlmostEqual(math.dist(cmds[1]["args"][-2:],[.5,.5]),math.hypot(.08,.02))
        for l,w,b in ((0,.01,0),(.08,.05,0),(.08,.01,.04)):
            with self.assertRaises(ValueError): s.tapered_tip([.5,.5],[1,0],l,w,b)

    def test_compare_replay_and_preview(self):
        for domain,families in s.FAMILIES.items():
            seed=s.v3.v2.TRAIN_GROUPS[domain][0]
            for family in families:
                for i in (0,7,19):
                    with self.subTest(family=family,index=i):
                        x=s.compare(domain,family,seed,i);c=x["candidate"];q=c["input"]
                        self.assertEqual(x,s.compare(domain,family,seed,i))
                        self.assertEqual(c["target"],s.construct(domain,q["baseline_input"],
                            q["branch_edits"],q["detail_params"],q["silhouette_params"]))
                        old=x["previous_candidate"]["target"]["geometry"];g=c["target"]["geometry"]
                        for field,ids in c["target"]["added_part_ids"].items():
                            self.assertEqual(g[field][:len(old[field])],old[field])
                            self.assertEqual(len(ids),len(set(ids)))
                            expected=(9 if family=="hydra" else 2) if domain=="monster" else 3*sum(p["kind"]=="leaf" for p in old[field])
                            self.assertEqual(len(ids),expected)
                        self.assertFalse(c["training_approved"]);self.assertFalse(c["art_approved"])
                        for view in ("rest","posed"):
                            root=ET.fromstring(preview.render(x,view))
                            field=view+"_parts" if domain=="monster" else "parts"
                            paths=root.findall(".//{http://www.w3.org/2000/svg}path")
                            self.assertEqual(len(paths),len(x["baseline"]["target"][field])+len(old[field])+len(g[field]))
                            self.assertTrue(all(p.get("d").endswith("Z") for p in paths))
        with self.assertRaises(ValueError): s.compare("monster","hydra",9701,0)
        with self.assertRaises(ValueError): s.compare("vegetation","willow",9801,0)

    def test_preview_rejects_invalid_program(self):
        with self.assertRaises(ValueError): preview.path_data({"schema":"bad"})
