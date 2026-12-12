"""Procedural bump shading: bounds, deterministic render and legacy identity."""
import copy
import math
import unittest
from unittest.mock import patch

from a7_dataset import foundation_assembly as assembly
from a7_dataset import foundation_appearance_comparison as comparison
from a7_dataset.volume_engine.volume_relief import gradient, perturb
from a7_dataset.volume_engine.volumetric import mesh, render
from a7_dataset.volume_engine.volume_materials import settings
from test_assembly_appearance import scene


def profile(pattern="grooves",strength=.4):
    return {"reliefPattern":pattern,"reliefStrength":strength,"reliefFrequency":27}


class ReliefTests(unittest.TestCase):
    def test_unit_normals_and_bounded_tangent(self):
        n=(0.,-1.,0.)
        for pattern in ("grooves","hammered"):
            for point in ((0.,0.,0.),(.17,.31,.62),(-.4,.5,.6)):
                g=gradient(point,pattern,27)
                self.assertLessEqual(math.hypot(*g),1+1e-12)
                changed=perturb(point,n,profile(pattern))
                self.assertAlmostEqual(math.hypot(*changed),1)
                self.assertGreaterEqual(sum(a*b for a,b in zip(n,changed)),1/math.sqrt(1+.4**2)-1e-12)
                self.assertEqual(changed,perturb(point,n,profile(pattern)))
                self.assertIs(perturb(point,n,profile(pattern,0)),n)

    def test_no_geometry_change_and_zero_strength_identity(self):
        plain=assembly.solve(scene())["recipe"]
        for pattern in ("grooves","hammered"):
            data=scene()
            data["parts"][0]["material_profile"]=profile(pattern,0)
            recipe=assembly.solve(data)["recipe"]
            self.assertEqual(mesh(plain),mesh(recipe))
            a=render(plain,mesh(plain),"south",64)
            b=render(recipe,mesh(recipe),"south",64)
            self.assertEqual(a.tobytes(),b.tobytes())

    def test_visual_difference_and_alpha_invariance(self):
        for pattern in ("grooves","hammered"):
            data=scene()
            data["parts"][0]["material_profile"]=profile(pattern)
            data["lighting"]={"direction":[-.45,-.55,.7],"ambient":.35,"diffuse":.65,
                              "specular":.3,"shadows":True}
            request={"source":data,"size":64,"supersample":2}
            original=copy.deepcopy(request)
            result=comparison.compare(request)
            self.assertEqual(request,original)
            self.assertTrue(result["metrics"]["alpha_equal"])
            self.assertGreater(result["metrics"]["overall"]["changed_pixels"],0)
            self.assertFalse(result["art_approved"])
            self.assertEqual(result,comparison.compare(request))

    def test_invalid_relief_rejected_before_mesh_and_by_settings(self):
        invalid=[{"reliefStrength":.2},dict(profile(),reliefPattern="unknown"),
                 dict(profile(),reliefStrength=True),dict(profile(),reliefStrength=.6),
                 dict(profile(),reliefFrequency=0),dict(profile(),reliefFrequency=float("nan"))]
        for bad in invalid:
            with self.subTest(bad=bad):
                data=scene()
                data["parts"][0]["material_profile"]=bad
                with patch.object(assembly.extrusion,"solve",side_effect=AssertionError("mesh before validation")):
                    with self.assertRaises(ValueError):
                        assembly.solve(data)
                recipe=assembly.solve(scene())["recipe"]
                recipe["materialProfiles"]={"surface_0":bad}
                with self.assertRaises(ValueError):
                    settings(recipe)

    def test_capabilities_and_expanded_profile(self):
        data=scene()
        data["parts"][0]["material_profile"]=profile()
        r=assembly.solve(data)
        self.assertEqual(r["recipe"]["materialProfiles"]["surface_0"],profile())
        self.assertEqual(assembly.capabilities()["appearance"]["materialProfile"]["reliefPattern"],
                         ["grooves","hammered"])
