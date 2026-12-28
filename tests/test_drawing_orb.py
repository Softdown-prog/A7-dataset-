import base64
import copy
import io
import tempfile
import unittest
from pathlib import Path
from PIL import Image

from a7_dataset import drawing_lab as dl, drawing_sessions as ds, drawing_worker as dw, drawing_orb as orb


class DrawingOrbTests(unittest.TestCase):
    def setUp(self):
        self.scene={"schema":dl.SCHEMA,"width":96,"height":96,"layers":[]}
        self.recipe={"schema":orb.SCHEMA,"prefix":"mana","center":[48,48],
                     "radius":20,"color":"#5685f0","opacity":.9,"core":.8,
                     "glow":.4,"filaments":3,"seed":42,"light":[-1,-1]}

    def applied(self,recipe):
        scene=copy.deepcopy(self.scene)
        for op in orb.plan(scene,recipe):
            ds._apply(scene,op)
        return scene

    def render(self,recipe):
        result=dl.preview({"scene":self.applied(recipe)})
        return Image.open(io.BytesIO(base64.b64decode(result["image"]["png_base64"]))),result

    def test_geometry_and_seed(self):
        layers=orb.make_layers(self.recipe)
        self.assertEqual(layers,orb.make_layers(self.recipe))
        self.assertEqual(len(layers),6)
        self.assertEqual([l["id"] for l in layers[:3]],["mana_halo","mana_body","mana_core"])
        self.assertEqual(layers[1]["box"],[28,28,40,40])
        self.assertEqual(layers[0]["box"],[24,24,48,48])
        alternate=orb.make_layers({**self.recipe,"seed":43})
        self.assertEqual(layers[:3],alternate[:3])
        self.assertNotEqual(layers[3:],alternate[3:])
        self.assertTrue(all(l["group"]=="mana" for l in layers))
        self.assertTrue(all(l["clips"]==[{"id":"mana_body","mode":"intersect"}] for l in layers[2:]))
        opposite=orb.make_layers({**self.recipe,"light":[1,1]})
        self.assertLess(layers[1]["gradient"]["center"][0],48)
        self.assertGreater(opposite[1]["gradient"]["center"][0],48)
        self.assertEqual(len(orb.make_layers({**self.recipe,"core":0,"glow":0,"filaments":0})),1)

    def test_alpha_and_exports(self):
        image,result=self.render(self.recipe)
        self.assertGreater(image.getpixel((48,48))[3],200)
        self.assertEqual(image.getpixel((2,2))[3],0)
        self.assertEqual(result["typescript"].count("createRadialGradient"),3)
        self.assertEqual(result["typescript"].count('ctx.clip("evenodd")'),4)
        self.assertFalse(result["art_approved"])
        no_halo,_=self.render({**self.recipe,"glow":0})
        self.assertEqual(no_halo.getpixel((70,48))[3],0)
        self.assertGreater(image.getpixel((70,48))[3],0)
        invisible,_=self.render({**self.recipe,"opacity":0})
        self.assertIsNone(invisible.getchannel("A").getbbox())

    def test_limits(self):
        for change in ({"prefix":"x"*41},{"radius":2},{"radius":129},{"glow":-1},
                       {"core":1.1},{"opacity":True},{"filaments":7},{"seed":True},
                       {"light":[0,0]},{"color":"bad"}):
            with self.assertRaises(ValueError):
                orb.plan(self.scene,{**self.recipe,**change})
        self.assertEqual(len(orb.make_layers({**self.recipe,"filaments":6})),9)
        with self.assertRaises(ValueError):
            orb.plan(self.applied(self.recipe),self.recipe)
        full={**self.scene,"layers":[{"id":f"l{i}","kind":"rect","box":[0,0,1,1],
              "fill":"#000000","opacity":1,"visible":True} for i in range(dl.MAX_LAYERS - 5)]}
        with self.assertRaises(ValueError):
            orb.plan(full,self.recipe)

    def test_worker_replay_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            ds.write(root,{"id":"mage","expected_revision":0,"scene":self.scene})
            payload={"id":"mage","expected_revision":1,"recipe":self.recipe,"note":"review orb"}
            dw.enqueue(root,{"id":"orb1","kind":"orb_static","payload":payload})
            first=dw.execute(root,"orb1","orb_static",payload)
            dw.serve(root,once=True)
            self.assertEqual(dw.status(root,"orb1")["status"],"completed")
            self.assertEqual(dw.result(root,"orb1")["result"],first)
            self.assertEqual(ds.read(root,"mage")["scene"],self.applied(self.recipe))
            ds.restore(root,{"id":"mage","expected_revision":2,"source_revision":1,"note":"restore"})
            self.assertEqual(ds.read(root,"mage")["scene"],self.scene)
