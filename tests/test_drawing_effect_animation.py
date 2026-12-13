import copy
from io import BytesIO
import base64
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from a7_dataset import drawing_effect_animation as anim
from a7_dataset import drawing_lab, drawing_water


class EffectAnimationTests(unittest.TestCase):
    def test_families_loop_and_determinism(self):
        for family in anim.OPERATORS:
            with self.subTest(family=family):
                clip=anim.example(family)
                original=copy.deepcopy(clip)
                a,recipe=anim.scene_at(clip,0)
                b,_=anim.scene_at(clip,1)
                self.assertEqual(a,b)
                self.assertEqual(recipe,clip["recipe"])
                op=anim.OPERATORS[family][0]
                static=[op.make_layer(recipe)] if family=="slime" else op.make_layers(recipe)
                self.assertEqual(a["layers"],static)
                mid,_=anim.scene_at(clip,.5)
                self.assertNotEqual(a,mid)
                self.assertEqual([x["id"] for x in a["layers"]],[x["id"] for x in mid["layers"]])
                first=anim.preview({"clip":clip,"frame":0})
                later=anim.preview({"clip":clip,"frame":6})
                self.assertNotEqual(first["image"]["sha256"],later["image"]["sha256"])
                self.assertEqual(first,anim.preview({"clip":clip,"frame":0}))
                with Image.open(BytesIO(base64.b64decode(later["image"]["png_base64"]))) as im:
                    self.assertEqual((im.mode,im.size),("RGBA",(96,96)))
                self.assertEqual(clip,original)

    def test_water_phase_and_static_parity(self):
        clip=anim.example("water")
        recipe=clip["recipe"]
        a=drawing_water.make_layers(recipe)
        b=drawing_water.make_layers(recipe,wave_phase=1.5)
        self.assertEqual(a[0],b[0])
        self.assertNotEqual(a[1]["points"],b[1]["points"])
        self.assertEqual(a,drawing_water.make_layers(recipe,wave_phase=0))

    def test_invalid_tracks_and_frame(self):
        clip=anim.example()
        for change in ({"tracks":{"seed":[[0,0],[1,0]]}},
                       {"tracks":{"fuel":[[0,.85],[1,.5]]}},
                       {"tracks":{"fuel":[[0,.85],[.5,float("nan")],[1,.85]]}},
                       {"wave_cycles":1},{"frame_count":True}):
            with self.assertRaises(ValueError):
                anim.validate(dict(clip,**change))
        with self.assertRaises(ValueError):
            anim.preview({"clip":clip,"frame":12})
        orb=anim.example("orb")
        orb["tracks"]["core"][1][1]=0
        with self.assertRaises(ValueError):
            anim.validate(orb)
        clip["loop"]=False
        clip["tracks"]["fuel"][-1][1]=.3
        self.assertEqual(anim.scene_at(clip,1)[1]["fuel"],.3)
        self.assertEqual(anim.frame_time(clip,11),1)

    def test_export_and_receipts(self):
        clip=anim.example("orb")
        clip.update(frame_count=4,width=64,height=64)
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"sequence"
            m=anim.export(clip,out)
            self.assertEqual(m["frame_count"],4)
            for frame in m["frames"]:
                for f in frame["files"].values():
                    raw=(out/f["path"]).read_bytes()
                    self.assertEqual((len(raw),anim.digest(raw)),(f["bytes"],f["sha256"]))
            with self.assertRaises(FileExistsError):
                anim.export(clip,out)
            self.assertFalse(m["training_approved"])

    def test_route(self):
        from a7_dataset.panel import route
        clip=route(None,"GET","/api/v1/drawing-lab/effects/animation-example")
        result=route(None,"POST","/api/v1/drawing-lab/effects/animation-preview",{"clip":clip,"frame":0})
        self.assertEqual(result["schema"],anim.RESULT)
