import copy
from io import BytesIO
import unittest

import numpy as np
from PIL import Image

from a7_dataset.graphics_core import surface_relief as relief
from a7_dataset.graphics_core import surface_passes as passes


def pixels(raw):
    with Image.open(BytesIO(raw)) as im:
        return np.array(im)


class ReliefTests(unittest.TestCase):
    def test_analytic_derivatives(self):
        h = {"offset":.4,"gradient":[.02,-.03],"relief":[]}
        for kind in relief.KINDS:
            term = {"kind":kind,"center":[.5,.5],"radii":[.4,.3],
                    "angle_deg":37,"amplitude":.04}
            if kind!="dome":
                term.update(frequency=2,phase=.3)
            h["relief"]=[term]
            relief.validate(h,[0,1])
            x=np.array([.51,.60,.45,.05])
            y=np.array([.48,.57,.61,.04])
            z,dx,dy=relief.evaluate(h,x,y)
            eps=1e-6
            fx=(relief.evaluate(h,x+eps,y)[0]-relief.evaluate(h,x-eps,y)[0])/(2*eps)
            fy=(relief.evaluate(h,x,y+eps)[0]-relief.evaluate(h,x,y-eps)[0])/(2*eps)
            np.testing.assert_allclose(dx,fx,atol=1e-7)
            np.testing.assert_allclose(dy,fy,atol=1e-7)
            self.assertTrue(np.isfinite(z).all())
            n=relief.normal_bytes(dx,dy).astype(float)/127.5-1
            self.assertLess(np.max(np.abs(np.linalg.norm(n,axis=1)-1)),.015)

    def test_dome_boundary_and_center(self):
        h={"offset":.2,"gradient":[0,0],"relief":[{"kind":"dome","center":[.5,.5],
           "radii":[.25,.25],"angle_deg":0,"amplitude":.3}]}
        z,dx,dy=relief.evaluate(h,np.array([.5,.75,.9]),np.full(3,.5))
        np.testing.assert_allclose(z,[.5,.2,.2])
        np.testing.assert_allclose(dx,0,atol=1e-12)
        np.testing.assert_allclose(dy,0,atol=1e-12)

    def test_contract_strict_and_legacy_unchanged(self):
        request=passes.relief_example()
        passes.validate(request)
        bad=copy.deepcopy(request)
        bad["height_range"]=[.25,.4]
        with self.assertRaises(ValueError):
            passes.validate(bad)
        bad=copy.deepcopy(request)
        bad["schema"]=passes.SCHEMA
        with self.assertRaises(ValueError):
            passes.validate(bad)
        bad=copy.deepcopy(request)
        bad["surfaces"]["cloth"]["height"]["relief"][0]["radii"]=[0,.3]
        with self.assertRaises(ValueError):
            passes.validate(bad)
        passes.validate(passes.example())

    def test_render_relief_independent_of_beauty_and_ids(self):
        if not passes.capabilities()["available"]:
            self.skipTest("optional Skia unavailable")
        request=passes.relief_example()
        request["scene"]["size"]=96
        flat=copy.deepcopy(request)
        for spec in flat["surfaces"].values():
            spec["height"]["relief"]=[]
        manifest,channels=passes.build(request)
        _,baseline=passes.build(flat)
        self.assertEqual(manifest["backend"],passes.RELIEF_BACKEND)
        for key in channels.keys()-{"normal","height"}:
            self.assertEqual(channels[key],baseline[key],key)
        for key in ("normal","height"):
            self.assertNotEqual(channels[key],baseline[key])
        mask=pixels(channels["coverage"])>0
        self.assertTrue(np.array_equal(pixels(channels["part_ids"])>0,mask))
        self.assertFalse(pixels(channels["height"])[~mask].any())
        self.assertEqual(manifest["height"]["model"],"plane_plus_compact_relief")
        self.assertFalse(manifest["channels"]["camera_depth"]["available"])

    def test_example_endpoint(self):
        from a7_dataset.panel import route
        self.assertEqual(route(None,"GET","/api/v1/graphics-relief-example"),passes.relief_example())
