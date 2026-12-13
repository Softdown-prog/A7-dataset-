from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from a7_dataset.graphics_core import effect_animation as animation, effect_atlas as atlas
from a7_dataset.graphics_core import effect_composition as bridge
from a7_dataset.batch import digest


class EffectAtlasTests(unittest.TestCase):
    def test_layout(self):
        self.assertEqual(atlas.layout(96,12,4096),[(0,12,4,3)])
        self.assertEqual(atlas.layout(512,32,2048),[(0,16,4,4),(16,16,4,4)])
        self.assertEqual(atlas.layout(96,5,192),[(0,4,2,2),(4,1,1,1)])
        with self.assertRaises(ValueError):
            atlas.layout(96,5,95)

    def test_actual_sequence_and_pixel_parity(self):
        if not animation.capabilities()["available"]:
            self.skipTest("optional Skia unavailable")
        clip=animation.example("fire")
        clip["effect"]["frame_count"]=5
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/"sequence"
            source=animation.export(clip,src)
            out=root/"atlas"
            with patch.object(bridge,"render_base",side_effect=AssertionError("no rerender")):
                m=atlas.export(src,out,max_edge=192)
                self.assertEqual(m,atlas.export(src,root/"again",max_edge=192))
            self.assertEqual([p["size"] for p in m["pages"]],[[192,192],[96,96]])
            self.assertEqual(set(m["shared"]),set(animation.SHARED))
            for name,meta in m["static_files"].items():
                raw=(out/name).read_bytes()
                self.assertEqual(digest(raw),meta["sha256"])
                if name!="source-sequence.json":
                    self.assertEqual(raw,(src/name).read_bytes())
            for p in m["pages"]:
                self.assertEqual(set(p["images"]),set(atlas.VARIABLE))
                for key,meta in p["images"].items():
                    raw=(out/meta["path"]).read_bytes()
                    self.assertEqual(digest(raw),meta["sha256"])
                    with Image.open(BytesIO(raw)) as im:
                        pixels=np.array(im)
                    for f in m["frames"]:
                        if f["page"]!=p["page"]:
                            continue
                        x,y,w,h=f["rect"]
                        original=source["frames"][f["frame"]]["images"][key]
                        with Image.open(src/original["path"]) as im:
                            np.testing.assert_array_equal(pixels[y:y+h,x:x+w],np.array(im))
            self.assertFalse(m["runtime_promotion"])
            with self.assertRaises(FileExistsError):
                atlas.export(src,out)
            bad=src/"frame-03"/"effects.png"
            bad.write_bytes(bad.read_bytes()+b"x")
            with self.assertRaises(ValueError):
                atlas.export(src,root/"bad",max_edge=192)
            self.assertFalse((root/"bad").exists())
            self.assertFalse(list(root.glob(".a7-effect-atlas-*")))
