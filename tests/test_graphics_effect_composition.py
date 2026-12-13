import copy
from io import BytesIO
import unittest

import numpy as np
from PIL import Image

from a7_dataset import drawing_lab
from a7_dataset.batch import digest
from a7_dataset.graphics_core import effect_composition as effect


class EffectCompositionTests(unittest.TestCase):
    def test_source_over_and_order(self):
        base=np.zeros((32,32,4),dtype=np.uint8)
        overlay=np.zeros_like(base)
        base[4:20,4:20]=[200,0,0,255]
        overlay[8:24,8:24]=[0,0,200,128]
        original=base.copy(),overlay.copy()
        front=effect.compose(base,overlay,"front")
        back=effect.compose(base,overlay,"behind")
        np.testing.assert_array_equal(front[10,10],[100,0,100,255])
        np.testing.assert_array_equal(back[10,10],[200,0,0,255])
        np.testing.assert_array_equal(front[22,22],overlay[22,22])
        np.testing.assert_array_equal(front[...,3],back[...,3])
        np.testing.assert_array_equal(base,original[0])
        np.testing.assert_array_equal(overlay,original[1])
        np.testing.assert_array_equal(effect.compose(base,np.zeros_like(base),"front"),base)
        with self.assertRaises(ValueError):
            effect.compose(base,overlay[:16],"front")

    def test_recipe_and_drawing_preview(self):
        r=effect.example()
        effect.validate(r)
        original=copy.deepcopy(r)
        preview=drawing_lab.preview({"scene":r["effects"]})
        raw,pixels=effect._read_effect(preview,r["effects"],96)
        self.assertEqual(digest(raw),preview["image"]["sha256"])
        self.assertTrue(np.any((pixels[...,3]>0)&(pixels[...,3]<255)))
        self.assertEqual(r,original)
        bad=copy.deepcopy(r)
        bad["effects"]["width"]=95
        with self.assertRaises(ValueError):
            effect.validate(bad)
        bad=copy.deepcopy(r)
        bad["placement"]="additive"
        with self.assertRaises(ValueError):
            effect.validate(bad)

    def test_real_bridge_preserves_base_and_scopes(self):
        if not effect.capabilities()["available"]:
            self.skipTest("optional Skia unavailable")
        r=effect.example()
        manifest,images=effect.build(r)
        self.assertEqual(set(images),{"base","effects","composite","effect_coverage","composite_coverage"})
        _,native=effect.surface_passes.build(r["base"])
        self.assertEqual(images["base"],native["beauty"])
        self.assertEqual(manifest["base_maps_scope"],"base_only_unmodified_not_composite")
        self.assertIn("normal",manifest["effect_maps_unavailable"])
        self.assertFalse(manifest["training_approved"])
        with Image.open(BytesIO(images["composite"])) as im, Image.open(BytesIO(images["composite_coverage"])) as coverage:
            np.testing.assert_array_equal(np.array(im)[...,3],np.array(coverage))
        for key,raw in images.items():
            self.assertEqual(digest(raw),manifest["channels"][key]["sha256"])

    def test_discovery(self):
        from a7_dataset.panel import route
        self.assertEqual(route(None,"GET","/api/v1/graphics-effect-composition-example"),effect.example())
