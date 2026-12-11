import unittest
from fractions import Fraction
from geometry_review_oracle import ring_area
from a7_dataset import geometry_smoothing as smooth
from a7_dataset import geometry_fantasy_bows as bows
from a7_dataset import geometry_inventory_icons as icons
from a7_dataset import geometry_fantasy_staffs as staffs

class GeometryReviewTests(unittest.TestCase):
    def test_oracle_fixtures(self):
        def cmd(op,*args): return {"op":op,"args":list(args)}
        sq=[cmd("moveTo",0,0),cmd("lineTo",4,0),cmd("lineTo",4,4),
            cmd("lineTo",0,4),cmd("closePath")]
        self.assertEqual(ring_area(sq,1),16)
        quad=[cmd("moveTo",0,0),cmd("quadraticCurveTo",2,3,4,0),cmd("closePath")]
        self.assertEqual(ring_area(quad,1),-4)
        cubic=[cmd("moveTo",0,0),cmd("bezierCurveTo",1,4,2,4,3,0),cmd("closePath")]
        self.assertEqual(ring_area(cubic,1),-6)

    def test_smoothing_actual_path_and_preserved_corners(self):
        for family in smooth.FAMILIES:
            for i in range(10):
                with self.subTest(family=family,index=i):
                    row=smooth.make(family,15001,i);t=row["target"]
                    self.assertEqual(ring_area(t["program"]["commands"],smooth.GRID),
                                     Fraction(*t["result_area_grid_rational"]))
                    pts=row["input"]["vertices_grid"]
                    for c in t["corners"]:
                        j=c["vertex_index"]
                        if c["kind"]=="sharp":
                            self.assertEqual(c["entry_grid_rational"],[[v,1] for v in pts[j]])
                            self.assertEqual(c["exit_grid_rational"],[[v,1] for v in pts[j]])

    def test_bow_icon_actual_path_area(self):
        for family in bows.FAMILIES:
            for i in range(10):
                t=bows.make(family,16001,i)["target"]
                self.assertEqual(abs(ring_area(t["outline"]["commands"],bows.GRID)),
                                 t["area_grid_squared"])

    def test_inventory_and_staff_part_areas(self):
        for m,seed in ((icons,17001),(staffs,18001)):
            for family in m.FAMILIES:
                for i in range(10):
                    t=m.make(family,seed,i)["target"]
                    parts=t["parts"] if m is staffs else [{"program":t["outline"],
                                        "twice_area_grid_squared":t["twice_area_grid_squared"]}]
                    for p in parts:
                        area=ring_area(p["program"]["commands"],m.GRID)
                        self.assertGreater(area,0)
                        self.assertEqual(2*area,p["twice_area_grid_squared"])
