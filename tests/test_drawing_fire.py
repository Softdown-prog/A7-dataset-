import base64
import copy
import io
import tempfile
import unittest
from pathlib import Path
from PIL import Image

from a7_dataset import drawing_lab as dl, drawing_sessions as ds, drawing_worker as dw, drawing_fire as fire


class DrawingFireTests(unittest.TestCase):
    def setUp(self):
        self.scene={"schema":dl.SCHEMA,"width":96,"height":96,"layers":[]}
        self.recipe={"schema":fire.SCHEMA,"prefix":"flame","origin":[48,76],
                     "rise":[0,-1],"size":[36,48],"fuel":.85,"temperature":.75,
                     "turbulence":.65,"tongues":3,"embers":3,"seed":42}

    def applied(self,recipe):
        scene=copy.deepcopy(self.scene)
        for op in fire.plan(scene,recipe):
            ds._apply(scene,op)
        return scene

    def test_seed_geometry_and_controls(self):
        layers=fire.make_layers(self.recipe)
        self.assertEqual(layers,fire.make_layers(self.recipe))
        self.assertEqual(len(layers),5)
        self.assertNotEqual(layers,fire.make_layers({**self.recipe,"seed":43}))
        self.assertNotEqual(layers[0]["points"],fire.make_layers({**self.recipe,"turbulence":0})[0]["points"])
        cooler=fire.make_layers({**self.recipe,"temperature":0})
        self.assertEqual(layers[0]["points"],cooler[0]["points"])
        self.assertNotEqual(layers[0]["gradient"],cooler[0]["gradient"])
        self.assertEqual(layers[1]["clips"],[{"id":"flame_body","mode":"intersect"}])
        for n in range(2,7):
            shape=fire.make_layers({**self.recipe,"tongues":n,"embers":0})
            self.assertLessEqual(len(shape[0]["points"]),64)
            self.assertEqual(len(shape),2)
        sideways=fire.make_layers({**self.recipe,"rise":[1,0],"embers":0})
        self.assertGreater(max(p[0] for p in sideways[0]["points"]),48)
        self.assertTrue(all(l["group"]=="flame" for l in layers))

    def test_render_and_extinguish(self):
        result=dl.preview({"scene":self.applied(self.recipe)})
        im=Image.open(io.BytesIO(base64.b64decode(result["image"]["png_base64"])))
        self.assertEqual(im.getpixel((2,2))[3],0)
        self.assertGreater(im.getpixel((48,72))[3],100)
        self.assertIn("createLinearGradient",result["typescript"])
        self.assertIn("createRadialGradient",result["typescript"])
        self.assertIn('ctx.clip("evenodd")',result["typescript"])
        self.assertFalse(result["art_approved"])
        extinct=dl.preview({"scene":self.applied({**self.recipe,"fuel":0})})
        empty=Image.open(io.BytesIO(base64.b64decode(extinct["image"]["png_base64"])))
        self.assertIsNone(empty.getchannel("A").getbbox())

    def test_validation(self):
        for change in ({"prefix":"x"*41},{"rise":[0,0]},{"size":[2,40]},
                       {"tongues":7},{"embers":9},{"fuel":-1},{"temperature":1.1},{"seed":True}):
            with self.assertRaises(ValueError):
                fire.plan(self.scene,{**self.recipe,**change})
        with self.assertRaises(ValueError):
            fire.plan(self.applied(self.recipe),self.recipe)

    def test_worker_replay_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            ds.write(root,{"id":"campfire","expected_revision":0,"scene":self.scene})
            payload={"id":"campfire","expected_revision":1,"recipe":self.recipe,"note":"review flame"}
            dw.enqueue(root,{"id":"fire1","kind":"fire_static","payload":payload})
            first=dw.execute(root,"fire1","fire_static",payload)
            dw.serve(root,once=True)
            self.assertEqual(dw.status(root,"fire1")["status"],"completed")
            self.assertEqual(dw.result(root,"fire1")["result"],first)
            self.assertEqual(ds.read(root,"campfire")["scene"],self.applied(self.recipe))
            ds.restore(root,{"id":"campfire","expected_revision":2,"source_revision":1,"note":"restore"})
            self.assertEqual(ds.read(root,"campfire")["scene"],self.scene)
