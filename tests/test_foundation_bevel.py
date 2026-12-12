"""Equal-width convex chamfers: real mesh, topology and volume."""
import copy
import math
import unittest
from collections import Counter

from a7_dataset import foundation_authoring, foundation_extrusion as extrusion
from a7_dataset import foundation_assembly as assembly
from a7_dataset.volume_engine.volume_polygon_geometry import beveled_polygon_solid
from a7_dataset.volume_engine.volumetric import mesh
from test_foundation_extrusion import source


def rectangle():
    data=source()
    data["program"]=foundation_authoring.solve({"family":"rectangle","parameters":
        {"origin":[.2,.3],"width":.5,"height":.4}})["program"]
    return data


class BevelTests(unittest.TestCase):
    def test_rectangle_volume_and_closed_winding(self):
        data=rectangle()
        data["bevel"]=.04
        before=copy.deepcopy(data)
        r=extrusion.solve(data)
        self.assertEqual(data,before)
        self.assertEqual(r,extrusion.solve(data))
        m=r["metrics"]
        self.assertEqual(m["vertices"],16)
        self.assertEqual(m["triangles"],28)
        self.assertEqual(m["vertices"]-m["edges"]+m["triangles"],2)
        w,h,t,b=.5,.4,.2,.04
        expected=(t-2*b)*w*h+2*b*(w*h-(w+h)*b+4*b*b/3)
        self.assertAlmostEqual(m["volume"],expected)
        self.assertAlmostEqual(m["section_area"],w*h)
        triangles=mesh(r["recipe"])
        directed=Counter((a,b) for _,_,face in triangles for a,b in zip(face,face[1:]+face[:1]))
        self.assertTrue(all(count==1 and directed[(b,a)]==1 for (a,b),count in directed.items()))
        ys=[p[1] for _,_,face in triangles for p in face]
        self.assertAlmostEqual(min(ys),-.1)
        self.assertAlmostEqual(max(ys),.1)

    def test_legacy_unchanged_and_reflection(self):
        data=rectangle()
        legacy=extrusion.solve(data)
        self.assertNotIn("bevel",legacy["recipe"]["parts"][0])
        self.assertEqual(legacy["metrics"]["triangles"],12)
        data["bevel"]=.025
        a=extrusion.solve(data)
        data["transform"]=[-1,0,0,1,1,0]
        b=extrusion.solve(data)
        self.assertAlmostEqual(a["metrics"]["volume"],b["metrics"]["volume"])

    def test_curve_budget_and_assembly_depth(self):
        data=source("circle")
        data["program"]=foundation_authoring.solve({"family":"circle","parameters":
            {"center":[.5,.5],"radius":.2}})["program"]
        data.update(curve_segments=128,bevel=.02)
        camera=data.pop("camera")
        scene={"contract":assembly.CONTRACT,"camera":camera,
               "parts":[{"id":"beveled","source":data,"depth_center":.5}]}
        result=assembly.solve(scene)
        self.assertEqual(result["metrics"]["triangles"],1020)
        self.assertEqual(result["metrics"]["triangle_upper_bound"],1020)
        ys=[p[1] for _,_,face in mesh(result["recipe"]) for p in face]
        self.assertAlmostEqual(min(ys),.4)
        self.assertAlmostEqual(max(ys),.6)

    def test_invalid_width_and_concave_polygon(self):
        for bevel in (0,-.01,.1,True,float("nan")):
            with self.subTest(bevel=bevel):
                with self.assertRaises(ValueError):
                    extrusion.solve(dict(rectangle(),bevel=bevel))
        concave=[(0,0,0),(1,0,0),(1,0,1),(.4,0,.4),(0,0,1)]
        with self.assertRaisesRegex(ValueError,"convex"):
            beveled_polygon_solid(concave,.5,.1)
        narrow=[(0,0,0),(1,0,0),(1,0,.1),(0,0,.1)]
        with self.assertRaises(ValueError):
            beveled_polygon_solid(narrow,.5,.06)

    def test_regions_rejected_without_fallback(self):
        for field in ({"region":{}},{"shape_boolean":{},"mesh_resolution":16}):
            with self.assertRaisesRegex(ValueError,"bevel"):
                extrusion.solve(dict(rectangle(),bevel=.02,**field))
