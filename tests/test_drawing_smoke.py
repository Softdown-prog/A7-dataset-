import base64
import copy
import io
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from a7_dataset import drawing_lab as dl, drawing_sessions as ds, drawing_worker as dw, drawing_smoke as smoke


class DrawingSmokeTests(unittest.TestCase):
    def setUp(self):
        self.scene={"schema":dl.SCHEMA,"width":96,"height":96,"layers":[]}
        self.recipe={"schema":smoke.SCHEMA,"prefix":"smoke","origin":[48,78],
                     "drift":[0,-1],"length":48,"radius":9,"spread":.7,
                     "density":.65,"turbulence":.5,"dissipation":.8,
                     "color":"#66717a","seed":42,"puffs":8}

    def applied(self,recipe):
        scene=copy.deepcopy(self.scene)
        for op in smoke.plan(scene,recipe):
            ds._apply(scene,op)
        return scene

    def test_geometry_and_seed(self):
        layers=smoke.make_layers(self.recipe)
        self.assertEqual(layers,smoke.make_layers(self.recipe))
        self.assertEqual(len(layers),8)
        self.assertEqual(layers[-1]["gradient"]["center"],[48,78])
        self.assertEqual(layers[0]["gradient"]["center"][1],30)
        self.assertGreater(layers[0]["gradient"]["radius"],layers[-1]["gradient"]["radius"])
        self.assertLess(layers[0]["opacity"],layers[-1]["opacity"])
        self.assertNotEqual(layers,smoke.make_layers({**self.recipe,"seed":43}))
        calm={**self.recipe,"turbulence":0}
        self.assertEqual(smoke.make_layers(calm),smoke.make_layers({**calm,"seed":43}))
        self.assertTrue(all(l["group"]=="smoke" and l["gradient"]["stops"][-1]["alpha"]==0 for l in layers))
        turned=smoke.make_layers({**calm,"drift":[1,0]})
        self.assertEqual(turned[0]["gradient"]["center"],[96,78])

    def test_render_and_dissipation(self):
        result=dl.preview({"scene":self.applied(self.recipe)})
        im=Image.open(io.BytesIO(base64.b64decode(result["image"]["png_base64"])))
        self.assertEqual(im.getpixel((2,2))[3],0)
        self.assertGreater(im.getpixel((48,78))[3],100)
        self.assertLess(im.getpixel((48,30))[3],im.getpixel((48,78))[3])
        self.assertEqual(result["typescript"].count("createRadialGradient"),8)
        self.assertFalse(result["art_approved"])
        invisible=dl.preview({"scene":self.applied({**self.recipe,"density":0})})
        empty=Image.open(io.BytesIO(base64.b64decode(invisible["image"]["png_base64"])))
        self.assertIsNone(empty.getchannel("A").getbbox())
        self.assertEqual(smoke.make_layers({**self.recipe,"dissipation":1})[0]["opacity"],0)

    def test_validation(self):
        for change in ({"prefix":"x"*41},{"drift":[0,0]},{"length":256},{"radius":0},
                       {"puffs":17},{"density":1.1},{"seed":True},{"color":"bad"}):
            with self.assertRaises(ValueError):
                smoke.plan(self.scene,{**self.recipe,**change})
        with self.assertRaises(ValueError):
            smoke.plan(self.applied(self.recipe),self.recipe)

    def test_worker_replay_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            ds.write(root,{"id":"campfire","expected_revision":0,"scene":self.scene})
            payload={"id":"campfire","expected_revision":1,"recipe":self.recipe,"note":"review smoke"}
            dw.enqueue(root,{"id":"smoke1","kind":"smoke_static","payload":payload})
            first=dw.execute(root,"smoke1","smoke_static",payload)
            dw.serve(root,once=True)
            self.assertEqual(dw.status(root,"smoke1")["status"],"completed")
            self.assertEqual(dw.result(root,"smoke1")["result"],first)
            self.assertEqual(ds.read(root,"campfire")["scene"],self.applied(self.recipe))
            ds.restore(root,{"id":"campfire","expected_revision":2,"source_revision":1,"note":"restore"})
            self.assertEqual(ds.read(root,"campfire")["scene"],self.scene)
