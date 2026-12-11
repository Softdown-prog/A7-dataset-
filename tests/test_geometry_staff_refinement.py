import unittest
from fractions import Fraction
from geometry_review_oracle import ring_area
from a7_dataset import geometry_staff_refinement as r
from a7_dataset import geometry_fantasy_staffs as v1

class StaffRefinementTests(unittest.TestCase):
    def test_comparison_and_actual_curves(self):
        for family in r.FAMILIES:
            for index in (0,9,19):
                with self.subTest(family=family,index=index):
                    out=r.compare(family,18001,index)
                    self.assertEqual(out,r.compare(family,18001,index))
                    self.assertEqual(out["baseline"],v1.make(family,18001,index))
                    c=out["candidate"];t=c["target"]
                    self.assertEqual(c["baseline_sample_id"],out["baseline"]["sample_id"])
                    self.assertEqual(len(t["parts"]),6)
                    self.assertGreater(t["rounded_corners"],0)
                    self.assertGreater(t["sharp_corners"],0)
                    self.assertIn("quadraticCurveTo",[x["op"] for x in t["parts"][1]["program"]["commands"]])
                    for p in t["parts"]:
                        self.assertEqual(ring_area(p["program"]["commands"],r.GRID),
                                         Fraction(*p["area_grid_rational"]))
                    self.assertFalse(c["art_approved"])
                    self.assertFalse(c["training_approved"])

    def test_rejects_bad_details_and_preserves_contact(self):
        q=r.compare("ivy",18001,0)["candidate"]["input"]
        def build(**changes):
            a={**q,**changes}
            return r.construct(a["crown_grid"],a["shaft_grid"],a["ornament_grid"],
                               a["crown_trims"],a["gem_grid"],a["bands_grid"])
        bad=q["crown_trims"][:]
        base=max(p[1] for p in q["crown_grid"])
        bad[next(i for i,p in enumerate(q["crown_grid"]) if p[1]==base)]=2
        with self.assertRaisesRegex(ValueError,"contact endpoints"): build(crown_trims=bad)
        with self.assertRaises(ValueError): build(gem_grid=q["ornament_grid"])
        with self.assertRaisesRegex(ValueError,"details overlap"):
            build(bands_grid=[q["ornament_grid"],q["bands_grid"][1]])
        with self.assertRaises(ValueError): r.compare("ivy",18901,0)
        with self.assertRaises(ValueError): r.compare("ivy",18001,20)

    def test_strict_containment_concavity(self):
        host=[[0,0],[10,0],[10,10],[7,10],[7,3],[3,3],[3,10],[0,10]]
        self.assertTrue(r.contains(host,[[1,1],[2,1],[2,2],[1,2]]))
        self.assertFalse(r.contains(host,[[1,5],[9,5],[9,6],[1,6]]))
        self.assertFalse(r.contains(host,[[0,1],[2,1],[2,2],[0,2]]))
