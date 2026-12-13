import copy
from io import BytesIO
import base64
import unittest

import numpy as np
from PIL import Image

from a7_dataset import drawing_lab
from a7_dataset.graphics_core import effect_emission as emission, effect_composition as bridge
from a7_dataset.batch import digest


def render(scene):
    result=drawing_lab.preview({"scene":scene})
    with Image.open(BytesIO(base64.b64decode(result["image"]["png_base64"]))) as image:
        return np.array(image)


class EffectEmissionTests(unittest.TestCase):
    def test_alpha_and_non_emissive_occlusion(self):
        def rect(ident,box,opacity):
            return {"id":ident,"kind":"rect","box":box,"fill":"#ff0000",
                    "visible":True,"opacity":opacity}
        scene={"schema":drawing_lab.SCHEMA,"width":32,"height":32,
               "layers":[rect("fire",[2,2,28,28],1),rect("smoke",[8,8,12,12],.5)]}
        original=copy.deepcopy(scene)
        painted=render(scene)
        declared={"fire":{"rgb":[255,128,32],"strength":1,"light":None}}
        light=render(emission.emission_scene(scene,declared))
        np.testing.assert_array_equal(light[...,3],painted[...,3])
        self.assertEqual(int(light[5,5,0]),255)
        self.assertTrue(110<=int(light[14,14,0])<=145)
        self.assertFalse(render(emission.emission_scene(scene,{}))[...,:3].any())
        self.assertEqual(scene,original)

    def test_example_and_proxies(self):
        r=emission.example()
        emission.validate(r)
        self.assertEqual(len(emission.point_proxies(r)),2)
        for layer in r["effects"]["layers"]:
            if layer["id"]=="flame_core":
                layer["visible"]=False
        self.assertEqual(len(emission.point_proxies(r)),1)
        r["emission"]["orb_core"]["strength"]=0
        self.assertFalse(emission.point_proxies(r))
        for change in ({"rgb":[256,0,0]},{"strength":float("nan")},
                       {"light":{"position":[0,0,0],"range":0,"intensity":1}}):
            bad=emission.example()
            bad["emission"]["orb_core"].update(change)
            with self.assertRaises(ValueError):
                emission.validate(bad)
        bad=emission.example()
        bad["base"]=bad["base"]["surface"]
        with self.assertRaises(ValueError):
            emission.validate(bad)
        bad=emission.example()
        bad["base"]["lighting"]["lights"]=[{"kind":"directional","direction":[0,0,1],
                       "rgb":[255,255,255],"intensity":1}]*7
        with self.assertRaises(ValueError):
            emission.validate(bad)

    def test_real_base_relighting_and_legacy_parity(self):
        if not emission.capabilities()["available"]:
            self.skipTest("optional Skia unavailable")
        r=emission.example()
        original=copy.deepcopy(r)
        m,maps=emission.build(r)
        self.assertEqual(r,original)
        self.assertNotEqual(maps["base"],maps["base_relit"])
        self.assertNotIn("emissive",m["effect_maps_unavailable"])
        for key,raw in maps.items():
            self.assertEqual(digest(raw),m["channels"][key]["sha256"])
        r["emission"]={}
        _,unlit=emission.build(r)
        legacy={k:r[k] for k in ("base","effects","placement")} | {"schema":bridge.SCHEMA}
        _,old=bridge.build(legacy)
        for key in old:
            self.assertEqual(old[key],unlit[key])
        self.assertEqual(unlit["base"],unlit["base_relit"])
        self.assertFalse(m["training_approved"])

    def test_discovery(self):
        from a7_dataset.panel import route
        self.assertEqual(route(None,"GET","/api/v1/graphics-effect-emission-example"),emission.example())
