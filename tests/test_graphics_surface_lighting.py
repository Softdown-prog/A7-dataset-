import copy
import unittest

import numpy as np

from a7_dataset.maps import encode
from a7_dataset.batch import digest
from a7_dataset.graphics_core import surface_lighting as light
from a7_dataset.graphics_core import surface_passes as passes


def fixture():
    size=32
    alpha=np.full((size,size),255,dtype=np.uint8)
    alpha[:2]=0
    def rgba(rgb):
        a=np.zeros((size,size,4),dtype=np.uint8)
        a[alpha>0,:3]=rgb
        a[...,3]=alpha
        return a
    maps={"albedo":encode(rgba([100,100,100])),
          "normal":encode(rgba([128,128,255])),
          "emissive":encode(rgba([0,0,0])),
          "coverage":encode(alpha),
          "height":encode(np.zeros((size,size),dtype=np.uint16)),
          "material_ids":encode((alpha>0).astype(np.uint8))}
    manifest={"size":[size,size],"height":{"range":[0,1]},
              "materials":[{"name":"metal","code":1}]}
    settings={"ambient":{"rgb":[255,255,255],"intensity":0},"lights":[],
              "default_material":{"roughness":.5,"metallic":0,"specular":0},
              "materials":{},"exposure":0}
    return manifest,maps,settings


class LightingTests(unittest.TestCase):
    def test_dark_and_emission_only(self):
        m,maps,s=fixture()
        a=light.shade(m,maps,s)
        self.assertFalse(a[...,:3].any())
        np.testing.assert_array_equal(a[...,3],light._read(maps["coverage"]))
        emission=light._read(maps["emissive"])
        emission[4:8,4:8,:3]=[50,100,150]
        maps["emissive"]=encode(emission)
        np.testing.assert_array_equal(light.shade(m,maps,s),emission)

    def test_direction_and_point_range(self):
        m,maps,s=fixture()
        s["lights"]=[{"kind":"directional","direction":[0,0,1],"rgb":[255]*3,"intensity":1}]
        front=light.shade(m,maps,s)
        self.assertGreater(int(front[15,15,0]),90)
        s["lights"][0]["direction"]=[0,0,-1]
        self.assertFalse(light.shade(m,maps,s)[...,:3].any())
        s["lights"]=[{"kind":"point","position":[.25,.25,.3],"range":.7,
                     "rgb":[255]*3,"intensity":1}]
        point=light.shade(m,maps,s)
        self.assertGreater(int(point[8,8,0]),int(point[28,28,0]))
        self.assertEqual(int(point[28,28,0]),0)

    def test_material_specular_and_chunks(self):
        m,maps,s=fixture()
        s["lights"]=[{"kind":"directional","direction":[0,0,1],"rgb":[255]*3,"intensity":1}]
        s["materials"]["metal"]={"roughness":.2,"metallic":1,"specular":0}
        self.assertFalse(light.shade(m,maps,s)[...,:3].any())
        s["materials"]["metal"]["specular"]=1
        a=light.shade(m,maps,s)
        self.assertGreater(int(a[12,12,0]),0)
        s["lights"][0]["direction"]=[.25,0,1]
        sharp=light.shade(m,maps,s)
        s["materials"]["metal"]["roughness"]=.9
        broad=light.shade(m,maps,s)
        self.assertGreater(int(broad[12,12,0]),int(sharp[12,12,0]))
        from unittest.mock import patch
        with patch.object(light,"CHUNK",17):
            np.testing.assert_array_equal(broad,light.shade(m,maps,s))

    def test_reject_native_format_and_legend_mismatch(self):
        m,maps,s=fixture()
        alpha=light._read(maps["coverage"])
        for name,invalid in (("height",np.zeros((32,32),dtype=np.uint8)),
                             ("material_ids",(alpha>0).astype(np.uint16)),
                             ("coverage",alpha.astype(np.uint16))):
            bad=dict(maps)
            bad[name]=encode(invalid)
            with self.subTest(name=name),self.assertRaises(ValueError):
                light.shade(m,bad,s)
        for bad in (dict(m,height={"range":[1,0]}),
                    dict(m,materials=m["materials"]*2),
                    dict(m,materials=[{"name":"metal","code":256}])):
            with self.assertRaises(ValueError):
                light.shade(bad,maps,s)

    def test_contract_and_discovery(self):
        r=light.example()
        light.validate(r)
        for change in ({"exposure":float("nan")},
                       {"materials":{"absent":{"roughness":.5,"metallic":0,"specular":1}}},
                       {"lights":[{"kind":"directional","direction":[0,0,0],
                                   "rgb":[255]*3,"intensity":1}]},
                       {"lights":r["lighting"]["lights"]*5}):
            bad=copy.deepcopy(r)
            bad["lighting"].update(change)
            with self.assertRaises(ValueError):
                light.validate(bad)
        from a7_dataset.panel import route
        self.assertEqual(route(None,"GET","/api/v1/graphics-lighting-example"),r)

    def test_real_surface_relight_preserves_source_maps(self):
        if not passes.capabilities()["available"]:
            self.skipTest("optional Skia unavailable")
        r=light.example()
        r["surface"]["scene"]["size"]=96
        original=copy.deepcopy(r)
        report,raw,maps=light.build(r)
        self.assertEqual(original,r)
        self.assertEqual(report["image"]["sha256"],digest(raw))
        self.assertFalse(report["art_approved"])
        changed=copy.deepcopy(r)
        changed["lighting"]["lights"]=[]
        changed["lighting"]["ambient"]["intensity"]=0
        _,other_raw,other_maps=light.build(changed)
        self.assertNotEqual(raw,other_raw)
        self.assertEqual(maps,other_maps)
        np.testing.assert_array_equal(light._read(raw)[...,3],light._read(maps["coverage"]))
