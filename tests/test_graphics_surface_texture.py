import copy
from io import BytesIO
import unittest

import numpy as np
from PIL import Image

from a7_dataset.graphics_core import surface_texture as texture
from a7_dataset.graphics_core import surface_passes as passes


def pixels(raw):
    with Image.open(BytesIO(raw)) as image:
        return np.array(image)


class PigmentTextureTests(unittest.TestCase):
    def test_all_patterns_bounded_reproducible_seeded(self):
        x,y=np.meshgrid(np.linspace(-.2,1.2,33),np.linspace(0,1,29))
        outputs=[]
        for kind in texture.KINDS:
            spec=texture.preset(kind)
            a=texture.pattern(spec,x,y)
            b=texture.pattern(spec,x,y)
            np.testing.assert_array_equal(a,b)
            self.assertTrue(np.isfinite(a).all())
            self.assertLessEqual(np.max(np.abs(a)),1)
            self.assertGreater(np.std(a),.01)
            self.assertFalse(np.array_equal(a,texture.pattern(dict(spec,seed=730),x,y)))
            outputs.append(a.tobytes())
        self.assertEqual(len(set(outputs)),len(texture.KINDS))

    def test_alpha_and_identity_and_chunks(self):
        rgba=np.full((48,48,4),[110,95,80,255],dtype=np.uint8)
        rgba[:5,:,3]=0
        rgba[5,:,3]=100
        original=rgba.copy()
        spec=texture.preset("wood")
        a=texture.apply(rgba,spec)
        np.testing.assert_array_equal(a[...,3],rgba[...,3])
        np.testing.assert_array_equal(a[:5],rgba[:5])
        np.testing.assert_array_equal(rgba,original)
        np.testing.assert_array_equal(texture.apply(rgba,dict(spec,strength=0)),rgba)
        np.testing.assert_array_equal(texture.apply(rgba,None),rgba)
        self.assertFalse(np.array_equal(a[6:,:,:3],rgba[6:,:,:3]))
        from unittest.mock import patch
        with patch.object(texture,"CHUNK",17):
            np.testing.assert_array_equal(a,texture.apply(rgba,spec))

    def test_zero_detail_skips_noise_with_exact_pixel_parity(self):
        from unittest.mock import patch
        rng=np.random.default_rng(729)
        rgba=rng.integers(0,256,(96,96,4),dtype=np.uint8)
        rgba[:24,:,3]=0
        def previous(spec,x,y,size):
            d=.25/size
            p=sum(texture.pattern(spec,x+dx,y+dy) for dx in (-d,d) for dy in (-d,d))*.25
            return p*texture.detail_weight(spec,size)
        for kind in texture.KINDS:
            spec=dict(texture.preset(kind),frequency=[64,64])
            self.assertEqual(texture.detail_weight(spec,96),0)
            with patch.object(texture,"sampled_pattern",side_effect=previous):
                expected=texture.apply(rgba,spec)
            with patch.object(texture,"pattern",side_effect=AssertionError("unneeded noise")):
                actual=texture.apply(rgba,spec)
            np.testing.assert_array_equal(actual,expected)
            np.testing.assert_array_equal(actual[...,3],rgba[...,3])

    def test_filter_and_strict_contract(self):
        spec=texture.preset("weave")
        self.assertLess(texture.detail_weight(spec,32),texture.detail_weight(spec,256))
        for changes in ({"seed":-1},{"frequency":[0,1]},{"strength":float("nan")},
                        {"kind":"unknown"},{"low_rgb":[0,0,256]},{"extra":1}):
            with self.assertRaises(ValueError):
                texture.validate(dict(spec,**changes))
        request=passes.texture_example()
        passes.validate(request)
        bad=copy.deepcopy(request)
        bad["schema"]=passes.RELIEF_SCHEMA
        with self.assertRaises(ValueError):
            passes.validate(bad)
        bad=copy.deepcopy(request)
        del bad["surfaces"]["wood"]["texture"]
        with self.assertRaises(ValueError):
            passes.validate(bad)
        passes.validate(passes.example())
        passes.validate(passes.relief_example())

    def test_render_only_albedo_changes(self):
        if not passes.capabilities()["available"]:
            self.skipTest("optional Skia unavailable")
        request=passes.texture_example()
        request["scene"]["size"]=128
        flat=copy.deepcopy(request)
        for surface in flat["surfaces"].values():
            surface["texture"]=None
        original=copy.deepcopy(request)
        manifest,maps=passes.build(request)
        _,baseline=passes.build(flat)
        self.assertEqual(request,original)
        self.assertEqual(manifest["backend"],passes.TEXTURE_BACKEND)
        self.assertEqual(len(manifest["texture"]["layers"]),7)
        for key in maps.keys()-{"albedo"}:
            self.assertEqual(maps[key],baseline[key],key)
        self.assertNotEqual(maps["albedo"],baseline["albedo"])
        np.testing.assert_array_equal(pixels(maps["albedo"])[...,3],pixels(maps["coverage"]))
        _,repeated=passes.build(request)
        self.assertEqual(maps,repeated)
        self.assertFalse(manifest["training_approved"])

    def test_panel_example(self):
        from a7_dataset.panel import route
        self.assertEqual(route(None,"GET","/api/v1/graphics-texture-example"),passes.texture_example())
