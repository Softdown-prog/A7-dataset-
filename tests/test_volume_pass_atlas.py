from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image

from a7_dataset.batch import digest
from a7_dataset.volume_engine import volume_animation_passes as passes
from a7_dataset.volume_engine import volume_pass_atlas as atlas
from test_volume_animation_preview import fixture


class AtlasTests(unittest.TestCase):
    def test_layout(self):
        self.assertEqual(atlas.layout(96,32,4096),[(0,32)])
        self.assertEqual(atlas.layout(1024,32,4096),[(n,4) for n in range(0,32,4)])
        with self.assertRaises(ValueError):
            atlas.layout(1024,4,2048)

    def test_native_16_bit(self):
        from a7_dataset.maps import encode
        value=np.arange(1024,dtype=np.uint16).reshape(32,32)*63
        raw=encode(value)
        np.testing.assert_array_equal(atlas.pixels(raw,"L16",32),value)
        with self.assertRaises(ValueError):
            atlas.pixels(raw,"L8",32)

    def test_real_sequence_lossless_atlas_and_corruption(self):
        recipe,clip=fixture()
        clip["frameCount"]=5
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/"sequence"
            passes.export(recipe,clip,src,32)
            out=root/"atlas"
            result=atlas.export(src,out,max_edge=128)
            self.assertEqual([p["size"] for p in result["pages"]],[[128,128],[32,128]])
            self.assertEqual(len(result["frames"]),20)
            self.assertFalse(result["runtime_promotion"])
            for page in result["pages"]:
                for key,meta in page["images"].items():
                    raw=(out/meta["path"]).read_bytes()
                    self.assertEqual(digest(raw),meta["sha256"])
                    self.assertEqual(tuple(raw[24:26]),atlas.PNG_TYPES[atlas.FORMATS[key]])
                    with Image.open(BytesIO(raw)) as image:
                        pixels=np.array(image)
                    for f in result["frames"]:
                        if f["page"]!=page["page"]:
                            continue
                        x,y,w,h=f["rect"]
                        native=(src/f["direction"]/f'{f["frame"]:02d}'/(key+".png")).read_bytes()
                        self.assertEqual(digest(native),f["source_png_sha256"][key])
                        np.testing.assert_array_equal(pixels[y:y+h,x:x+w],
                                                      atlas.pixels(native,atlas.FORMATS[key],32))
            self.assertEqual(json.loads((out/"atlas.json").read_bytes()),result)
            again=root/"again"
            self.assertEqual(atlas.export(src,again,max_edge=128),result)
            with self.assertRaises(FileExistsError):
                atlas.export(src,out,max_edge=128)
            path=src/"south"/"00"/"camera_depth.png"
            path.write_bytes(path.read_bytes()+b"x")
            bad=root/"bad"
            with self.assertRaises(ValueError):
                atlas.export(src,bad,max_edge=128)
            self.assertFalse(bad.exists())
            self.assertFalse(list(root.glob(".a7-pass-atlas-*")))
