import copy
import unittest
from unittest.mock import patch

import numpy as np

from a7_dataset.batch import digest
from a7_dataset.graphics_core import effect_occlusion as occ
from a7_dataset.graphics_core import effect_composition as bridge
from a7_dataset.graphics_core import effect_emission as emission


class EffectOcclusionTests(unittest.TestCase):
    def fixture(self):
        base=np.zeros((32,32,4),dtype=np.uint8)
        base[4:24,4:16]=[200,0,0,255]
        base[4:24,16:24]=[200,0,0,255]
        base[4,4:16,3]=128
        fx=np.zeros_like(base)
        fx[2:28,2:28]=[0,0,200,128]
        em=fx.copy()
        ids=np.zeros((32,32),dtype=np.uint8)
        ids[4:24,4:16]=1
        ids[4:24,16:24]=2
        parts=[{"id":"body","code":1},{"id":"arm","code":2}]
        return base,fx,em,ids,parts

    def test_mixed_order_and_edges(self):
        base,fx,em,ids,parts=self.fixture()
        before=[a.copy() for a in (base,fx,em,ids)]
        behind=occ.behind_mask(ids,base[...,3],parts,"front",{"body":"behind"})
        out,mask,visible,vis_em=occ.composite_parts(base,fx,em,behind)
        np.testing.assert_array_equal(out[10,10],base[10,10])
        np.testing.assert_array_equal(out[10,20],[100,0,100,255])
        np.testing.assert_array_equal(out[2,2],fx[2,2])
        self.assertEqual(int(visible[10,10]),0)
        self.assertEqual(int(visible[10,20]),128)
        self.assertEqual(int(visible[4,10]),64)
        self.assertEqual(int(mask[4,10]),128)
        np.testing.assert_array_equal(out[4,10],bridge.compose(base,fx,"behind")[4,10])
        np.testing.assert_array_equal(vis_em[...,3],visible)
        self.assertFalse(vis_em[visible==0,:3].any())
        for a,b in zip((base,fx,em,ids),before):
            np.testing.assert_array_equal(a,b)

    def test_uniform_order_parity(self):
        base,fx,em,ids,parts=self.fixture()
        # Fully transparent source pixels can retain arbitrary straight RGB.
        base[0,0,:3]=[9,17,33]
        fx[0,0,:3]=[71,13,29]
        for placement in ("front","behind"):
            mask=occ.behind_mask(ids,base[...,3],parts,placement,{})
            out,_,_,_=occ.composite_parts(base,fx,em,mask)
            np.testing.assert_array_equal(out,bridge.compose(base,fx,placement))
        bad=ids.copy()
        bad[10,10]=3
        with self.assertRaises(ValueError):
            occ.behind_mask(bad,base[...,3],parts,"front",{})
        with self.assertRaises(ValueError):
            occ.behind_mask(ids,base[...,3],parts,"front",{"absent":"behind"})
        bad=em.copy()
        bad[10,10,3]=0
        with self.assertRaises(ValueError):
            occ.composite_parts(base,fx,bad,ids>0)

    def test_recipe_and_route(self):
        r=occ.example()
        occ.validate(r)
        for override in ({"absent":"behind"},{"rune":"depth"}):
            bad=copy.deepcopy(r)
            bad["part_placement"]=override
            with self.assertRaises(ValueError):
                occ.validate(bad)
        from a7_dataset.panel import route
        self.assertEqual(route(None,"GET","/api/v1/graphics-effect-occlusion-example"),r)

    def test_real_native_base_reused_and_v2_parity(self):
        if not occ.capabilities()["available"]:
            self.skipTest("optional Skia unavailable")
        r=occ.example()
        original=copy.deepcopy(r)
        with patch.object(bridge,"render_base",wraps=bridge.render_base) as render:
            m,maps=occ.build(r)
            self.assertEqual(render.call_count,1)
        self.assertEqual(r,original)
        _,v2=emission.build(r["composition"])
        for key in ("base","base_relit","effects","effect_emissive","effect_coverage"):
            self.assertEqual(maps[key],v2[key])
        for key,raw in maps.items():
            self.assertEqual(digest(raw),m["channels"][key]["sha256"])
        r["part_placement"]={}
        _,uniform=occ.build(r)
        for key in v2:
            self.assertEqual(uniform[key],v2[key])
        self.assertFalse(m["runtime_promotion"])
