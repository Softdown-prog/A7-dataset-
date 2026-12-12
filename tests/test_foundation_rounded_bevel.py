"""Rounded convex cap transitions and legacy chamfer compatibility."""
import copy
import unittest
from collections import Counter
from unittest.mock import patch

from a7_dataset import foundation_extrusion as extrusion
from a7_dataset import foundation_assembly as assembly
from a7_dataset.volume_engine.volume_polygon_geometry import beveled_polygon_solid
from a7_dataset.volume_engine.volumetric import mesh
from test_foundation_bevel import rectangle


class RoundedBevelTests(unittest.TestCase):
    def test_segment_counts_winding_and_volume(self):
        source=rectangle()
        source["bevel"]=.04
        straight=extrusion.solve(source)
        previous=straight["metrics"]["volume"]
        for segments in (2,3,4,8):
            data=dict(source,bevel_segments=segments)
            original=copy.deepcopy(data)
            r=extrusion.solve(data)
            self.assertEqual(data,original)
            self.assertEqual(r,extrusion.solve(data))
            m=r["metrics"]
            self.assertEqual(m["vertices"],8*(segments+1))
            self.assertEqual(m["triangles"],16*(segments+1)-4)
            self.assertEqual(m["vertices"]-m["edges"]+m["triangles"],2)
            self.assertEqual(m["bevel_segments"],segments)
            self.assertGreater(m["volume"],straight["metrics"]["volume"])
            self.assertLess(m["volume"],m["section_area"]*source["thickness"])
            self.assertGreater(m["volume"],previous)
            previous=m["volume"]
            faces=mesh(r["recipe"])
            edges=Counter((a,b) for _,_,face in faces for a,b in zip(face,face[1:]+face[:1]))
            self.assertTrue(all(count==1 and edges[(b,a)]==1 for (a,b),count in edges.items()))
            ys=[p[1] for _,_,face in faces for p in face]
            self.assertAlmostEqual(min(ys),-.1)
            self.assertAlmostEqual(max(ys),.1)

    def test_one_segment_legacy_path(self):
        pts=[(0,0,0),(1,0,0),(1,0,1),(0,0,1)]
        self.assertEqual(beveled_polygon_solid(pts,.4,.1),
                         beveled_polygon_solid(pts,.4,.1,segments=1))
        data=dict(rectangle(),bevel=.04)
        r=extrusion.solve(data)
        self.assertNotIn("bevelSegments",r["recipe"]["parts"][0])
        self.assertNotIn("bevel_segments",r["metrics"])
        self.assertEqual(r["metrics"]["triangles"],28)

    def test_invalid_segments_and_missing_width(self):
        for segments in (0,1,9,2.5,True,None):
            with self.subTest(segments=segments):
                with self.assertRaises(ValueError):
                    extrusion.solve(dict(rectangle(),bevel=.04,bevel_segments=segments))
        with self.assertRaises(ValueError):
            extrusion.solve(dict(rectangle(),bevel_segments=4))

    def test_assembly_preserves_rounded_recipe_and_budget(self):
        data=dict(rectangle(),bevel=.04,bevel_segments=8)
        camera=data.pop("camera")
        scene={"contract":assembly.CONTRACT,"camera":camera,
               "parts":[{"id":"round","depth_center":.4,"source":data}]}
        r=assembly.solve(scene)
        self.assertEqual(r["recipe"]["parts"][0]["bevelSegments"],8)
        self.assertEqual(r["metrics"]["triangle_upper_bound"],4604)
        self.assertEqual(r["metrics"]["triangles"],140)
        ys=[p[1] for _,_,face in mesh(r["recipe"]) for p in face]
        self.assertAlmostEqual(min(ys),.3)
        self.assertAlmostEqual(max(ys),.5)
        scene["parts"]=[dict(scene["parts"][0],id=f"part_{i}") for i in range(66)]
        with patch.object(assembly.extrusion,"solve",side_effect=AssertionError("budget too late")):
            with self.assertRaisesRegex(ValueError,"budget"):
                assembly.solve(scene)

    def test_rounded_inset_still_rejects_invalid_contours(self):
        pts=[(0,0,0),(1,0,0),(1,0,.1),(0,0,.1)]
        with self.assertRaises(ValueError):
            beveled_polygon_solid(pts,.5,.06,segments=4)
