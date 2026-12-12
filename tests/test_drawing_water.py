import base64
import copy
import io
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from a7_dataset import drawing_lab as dl, drawing_sessions as ds, drawing_worker as dw, drawing_water as water


class DrawingWaterTests(unittest.TestCase):
    def setUp(self):
        self.scene={"schema":dl.SCHEMA,"width":96,"height":96,"layers":[]}
        self.recipe={"schema":water.SCHEMA,"prefix":"pond","center":[48,48],"size":[70,40],
                     "flow":[1,0],"color":"#3989b9","seed":42,"ripples":6,
                     "amplitude":.65,"reflection":.7,"translucency":.4}

    def applied(self,recipe):
        scene=copy.deepcopy(self.scene)
        for op in water.plan(scene,recipe):
            ds._apply(scene,op)
        return scene

    def test_geometry_seed_and_flow(self):
        layers=water.make_layers(self.recipe)
        self.assertEqual(len(layers),7)
        self.assertEqual(layers,water.make_layers(self.recipe))
        self.assertEqual(layers[0]["points"][0],[83,48])
        turned=water.make_layers({**self.recipe,"flow":[0,1]})
        self.assertEqual(turned[0]["points"][0],[48,83])
        self.assertEqual(layers[0],water.make_layers({**self.recipe,"seed":43})[0])
        self.assertNotEqual(layers[1:],water.make_layers({**self.recipe,"seed":43})[1:])
        self.assertNotEqual(layers[1]["points"],water.make_layers({**self.recipe,"amplitude":0})[1]["points"])
        for l in layers[1:]:
            self.assertEqual(l["group"],"pond")
            self.assertEqual(l["clips"],[{"id":"pond_body","mode":"intersect"}])
            self.assertEqual(len(l["points"]),34)

    def test_alpha_export_and_calm_surface(self):
        scene=self.applied(self.recipe)
        result=dl.preview({"scene":scene})
        im=Image.open(io.BytesIO(base64.b64decode(result["image"]["png_base64"])))
        self.assertEqual(im.getpixel((2,2))[3],0)
        self.assertGreater(im.getpixel((48,48))[3],100)
        self.assertLess(im.getpixel((48,48))[3],255)
        self.assertIn("createLinearGradient",result["typescript"])
        self.assertEqual(result["typescript"].count('ctx.clip("evenodd")'),6)
        calm=self.applied({**self.recipe,"ripples":0})
        self.assertEqual(len(calm["layers"]),1)
        self.assertEqual(calm["layers"][0],scene["layers"][0])
        self.assertNotEqual(dl.preview({"scene":calm})["image"]["sha256"],result["image"]["sha256"])

    def test_validation(self):
        for change in ({"prefix":"x"*41},{"size":[0,40]},{"flow":[0,0]},{"ripples":13},
                       {"reflection":-1},{"amplitude":1.1},{"seed":True},{"color":"bad"}):
            with self.assertRaises(ValueError):
                water.plan(self.scene,{**self.recipe,**change})
        with self.assertRaises(ValueError):
            water.plan(self.applied(self.recipe),self.recipe)

    def test_worker_replay_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            ds.write(root,{"id":"pond","expected_revision":0,"scene":self.scene})
            payload={"id":"pond","expected_revision":1,"recipe":self.recipe,"note":"review water"}
            dw.enqueue(root,{"id":"water1","kind":"water_static","payload":payload})
            first=dw.execute(root,"water1","water_static",payload)
            dw.serve(root,once=True)
            self.assertEqual(dw.status(root,"water1")["status"],"completed")
            self.assertEqual(dw.result(root,"water1")["result"],first)
            self.assertEqual(ds.read(root,"pond")["scene"],self.applied(self.recipe))
            ds.restore(root,{"id":"pond","expected_revision":2,"source_revision":1,"note":"restore"})
            self.assertEqual(ds.read(root,"pond")["scene"],self.scene)
