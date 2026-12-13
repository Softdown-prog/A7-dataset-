import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from a7_dataset.batch import digest
from a7_dataset.graphics_core import effect_animation as animation
from a7_dataset.graphics_core import effect_composition as bridge
from a7_dataset.graphics_core import effect_occlusion as occlusion


class CompositeAnimationTests(unittest.TestCase):
    def test_families_and_validation(self):
        for family in animation.temporal.OPERATORS:
            with self.subTest(family=family):
                clip=animation.example(family)
                old=copy.deepcopy(clip)
                animation.validate(clip)
                a,_=animation.frame_request(clip,0)
                b,_=animation.frame_request(clip,6)
                self.assertNotEqual(a["composition"]["effects"],b["composition"]["effects"])
                self.assertEqual(a["composition"]["base"],b["composition"]["base"])
                self.assertEqual(clip,old)
        for change in ({"part_placement":{"missing":"behind"}},
                       {"emission":{"missing":{"rgb":[255,0,0],"strength":1,"light":None}}},
                       {"placement":"depth"}):
            clip=animation.example()
            clip.update(change)
            with self.assertRaises(ValueError):
                animation.validate(clip)

    def test_actual_sequence_and_static_parity(self):
        if not animation.capabilities()["available"]:
            self.skipTest("optional Skia unavailable")
        clip=animation.example()
        clip["effect"]["frame_count"]=4
        original=copy.deepcopy(clip)
        with patch.object(bridge,"render_base",wraps=bridge.render_base) as render:
            prepared=animation.Prepared(clip)
            a,req,first=prepared.frame(0)
            b,_,mid=prepared.frame(2)
            self.assertEqual(render.call_count,1)
        _,ordinary=occlusion.build(req)
        self.assertEqual(first,ordinary)
        for key in animation.SHARED:
            self.assertEqual(first[key],mid[key])
        self.assertNotEqual(first["effects"],mid["effects"])
        self.assertNotEqual(first["effect_emissive"],mid["effect_emissive"])
        self.assertNotEqual(first["base_relit"],mid["base_relit"])
        self.assertEqual(clip,original)
        self.assertEqual(a["clip_sha256"],b["clip_sha256"])
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"sequence"
            with patch.object(bridge,"render_base",wraps=bridge.render_base) as render:
                manifest=animation.export(clip,out)
                self.assertEqual(render.call_count,1)
            self.assertEqual(len(manifest["frames"]),4)
            for frame in manifest["frames"]:
                self.assertEqual(set(frame["images"]),set(animation.CHANNELS))
                for item in frame["images"].values():
                    raw=(out/item["path"]).read_bytes()
                    self.assertEqual((len(raw),digest(raw)),(item["bytes"],item["sha256"]))
                for key in animation.SHARED:
                    self.assertEqual(frame["images"][key],manifest["shared"][key])
            self.assertFalse(manifest["runtime_promotion"])
            with self.assertRaises(FileExistsError):
                animation.export(clip,out)

    def test_invalid_frame_no_render(self):
        with patch.object(bridge,"render_base") as render:
            with self.assertRaises(ValueError):
                animation.preview({"clip":animation.example(),"frame":12})
            render.assert_not_called()

    def test_route_discovery(self):
        from a7_dataset.panel import route
        self.assertEqual(route(None,"GET","/api/v1/graphics-effect-animation-example"),animation.example())
