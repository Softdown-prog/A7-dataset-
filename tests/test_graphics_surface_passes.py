import copy
from io import BytesIO
import unittest

import numpy as np
from PIL import Image

from a7_dataset.batch import digest
from a7_dataset.graphics_core import render
from a7_dataset.graphics_core import surface_passes as passes


def pixels(raw):
    with Image.open(BytesIO(raw)) as im:
        return np.array(im)


class SurfacePassTests(unittest.TestCase):
    def test_contract_and_rejections(self):
        request=passes.example()
        passes.validate(request)
        bad=copy.deepcopy(request)
        del bad["surfaces"]["rune"]
        with self.assertRaises(ValueError):
            passes.validate(bad)
        bad=copy.deepcopy(request)
        bad["scene"]["layers"][0]["opacity"]=.5
        with self.assertRaises(ValueError):
            passes.validate(bad)
        bad=copy.deepcopy(request)
        bad["surfaces"]["rune"]["height"]["gradient"]=[2,0]
        with self.assertRaises(ValueError):
            passes.validate(bad)

    def test_maps_and_legacy_beauty(self):
        if not passes.capabilities()["available"]:
            self.skipTest("optional Skia unavailable")
        request=passes.example()
        request["scene"]["size"]=96
        original=copy.deepcopy(request)
        manifest,channels=passes.build(request)
        self.assertEqual(request,original)
        with render(request["scene"]) as old:
            self.assertTrue(np.array_equal(pixels(channels["beauty"]),np.asarray(old)))
        coverage=pixels(channels["coverage"])
        ids=pixels(channels["part_ids"])
        self.assertTrue(np.array_equal(coverage>0,ids>0))
        for key in ("beauty","albedo","normal","emissive"):
            self.assertTrue(np.array_equal(pixels(channels[key])[...,3],coverage))
        self.assertEqual(manifest["mask_groups"]["equipment"]["enchantment"],[4])
        self.assertFalse(manifest["channels"]["camera_depth"]["available"])
        self.assertFalse(manifest["training_approved"])
        for key,raw in channels.items():
            self.assertEqual(digest(raw),manifest["channels"][key]["sha256"])
        # Fully covered interior of each crystal facet, away from edges.
        n=pixels(channels["normal"])
        self.assertLess(n[48,40,0],128)
        self.assertGreater(n[48,56,0],128)
        self.assertTrue(pixels(channels["emissive"])[48,48,:3].any())
        self.assertFalse(pixels(channels["emissive"])[48,40,:3].any())
        changed=copy.deepcopy(request)
        changed["scene"]["layers"][1]["fill"]["rgba"]=[250,50,30,255]
        _,other=passes.build(changed)
        self.assertNotEqual(channels["beauty"],other["beauty"])
        for key in channels.keys()-{"beauty"}:
            self.assertEqual(channels[key],other[key],key)

    def test_panel_discovery(self):
        from a7_dataset.panel import route
        self.assertEqual(route(None,"GET","/api/v1/graphics-surface-example"),passes.example())
        self.assertEqual(route(None,"GET","/api/v1/capabilities")["graphics_surface_passes"]["schema"],
                         passes.SCHEMA)
        if passes.capabilities()["available"]:
            request=passes.example()
            request["scene"]["size"]=32
            result=route(None,"POST","/api/v1/graphics-surface-passes-preview",request)
            self.assertEqual(result["manifest"]["backend"],passes.BACKEND)
