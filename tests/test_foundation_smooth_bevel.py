"""Opt-in shading normals, unchanged geometry and legacy rendering."""
import copy
import math
import unittest

from a7_dataset import foundation_extrusion as extrusion
from a7_dataset import foundation_assembly as assembly
from a7_dataset.volume_engine.volumetric import mesh, render
from a7_dataset.volume_engine.volume_bevel_normals import rounded_corner_normals, interpolate
from test_foundation_bevel import rectangle


class SmoothBevelTests(unittest.TestCase):
    def recipes(self):
        data=dict(rectangle(),bevel=.04,bevel_segments=4)
        flat=extrusion.solve(data)
        smooth=extrusion.solve(dict(data,smooth_normals=True))
        return flat,smooth

    def test_geometry_unchanged_and_opt_in(self):
        flat,smooth=self.recipes()
        a,b=flat["recipe"],smooth["recipe"]
        self.assertEqual(mesh(a),mesh(b))
        self.assertNotEqual(flat["recipe_sha256"],smooth["recipe_sha256"])
        self.assertEqual(flat["metrics"],{k:v for k,v in smooth["metrics"].items()
                         if k not in ("smooth_normals","normal_mode")})
        self.assertEqual(rounded_corner_normals(a,mesh(a)),{})
        self.assertIs(b["parts"][0]["smoothNormals"],True)

    def test_unit_normals_continuity_and_hard_corners(self):
        _,smooth=self.recipes()
        recipe=smooth["recipe"]
        normals=rounded_corner_normals(recipe,mesh(recipe))
        n=4;s=4;first=2*(n-2)
        self.assertEqual(len(normals),4*n*s)
        # Two triangles of one quad agree along the diagonal; next ring
        # begins with the same corner normal. Adjacent contour edges differ.
        a,b=normals[first],normals[first+1]
        self.assertEqual(a[0],b[0])
        self.assertEqual(a[2],b[1])
        self.assertEqual(a[2],normals[first+2*n][0])
        self.assertNotEqual(a[2],normals[first+2][2])
        for corners in normals.values():
            for v in (*corners,interpolate(corners,.2,.3,.5)):
                self.assertAlmostEqual(math.hypot(*v),1)

    def test_alpha_invariant_rgb_changes(self):
        flat,smooth=self.recipes()
        for ss in (1,2):
            a=render(flat["recipe"],mesh(flat["recipe"]),"south",96,supersample=ss)
            b=render(smooth["recipe"],mesh(smooth["recipe"]),"south",96,supersample=ss)
            self.assertEqual(a.getchannel("A").tobytes(),b.getchannel("A").tobytes())
            self.assertNotEqual(a.tobytes(),b.tobytes())
            self.assertEqual(b.tobytes(),render(smooth["recipe"],mesh(smooth["recipe"]),"south",96,supersample=ss).tobytes())

    def test_invalid_options_and_native_validation(self):
        for value in (False,1,None,"true"):
            with self.assertRaises(ValueError):
                extrusion.solve(dict(rectangle(),bevel=.04,bevel_segments=4,smooth_normals=value))
        with self.assertRaises(ValueError):
            extrusion.solve(dict(rectangle(),bevel=.04,smooth_normals=True))
        _,smooth=self.recipes()
        recipe=copy.deepcopy(smooth["recipe"])
        del recipe["parts"][0]["bevelSegments"]
        with self.assertRaises(ValueError):
            mesh(recipe)

    def test_assembly_preserves_flag_and_hard_geometry(self):
        data=dict(rectangle(),bevel=.04,bevel_segments=4,smooth_normals=True)
        camera=data.pop("camera")
        scene={"contract":assembly.CONTRACT,"camera":camera,
               "parts":[{"id":"rounded","source":data,"depth_center":.3}]}
        r=assembly.solve(scene)
        self.assertTrue(r["recipe"]["parts"][0]["smoothNormals"])
        self.assertTrue(r["parts"][0]["metrics"]["smooth_normals"])
        self.assertTrue(rounded_corner_normals(r["recipe"],mesh(r["recipe"])))
