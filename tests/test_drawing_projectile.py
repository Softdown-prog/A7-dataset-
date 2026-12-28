import base64
import copy
import io
import tempfile
import unittest
from pathlib import Path
from PIL import Image

from a7_dataset import drawing_lab as dl, drawing_sessions as ds, drawing_worker as dw, drawing_projectile as projectile


class DrawingProjectileTests(unittest.TestCase):
    def setUp(self):
        self.scene={"schema":dl.SCHEMA,"width":96,"height":96,"layers":[]}
        self.recipe={"schema":projectile.SCHEMA,"prefix":"bolt","style":"energy",
                     "tip":[72,48],"direction":[1,0],"size":[24,12],"color":"#78a6ff",
                     "opacity":.9,"glow":.8,"trail_length":28,"trail_width":7,"trail_opacity":.7}

    def applied(self,recipe):
        scene=copy.deepcopy(self.scene)
        for op in projectile.plan(scene,recipe):
            ds._apply(scene,op)
        return scene

    def test_geometry_styles_and_direction(self):
        for style in projectile.STYLES:
            with self.subTest(style=style):
                recipe={**self.recipe,"style":style}
                layers=projectile.make_layers(recipe)
                self.assertEqual(layers,projectile.make_layers(recipe))
                self.assertEqual([l["id"] for l in layers],["bolt_trail","bolt_body","bolt_core"])
                self.assertEqual(max(p[0] for p in layers[1]["points"]),72)
                self.assertEqual(min(p[0] for p in layers[1]["points"]),48)
                self.assertEqual(min(p[0] for p in layers[0]["points"]),20)
                self.assertEqual(max(p[0] for p in layers[0]["points"]),48)
                self.assertEqual(layers[2]["clips"],[{"id":"bolt_body","mode":"intersect"}])
                turned=projectile.make_layers({**recipe,"direction":[0,-1]})
                self.assertEqual(min(p[1] for p in turned[1]["points"]),48)
                self.assertEqual(max(p[1] for p in turned[1]["points"]),72)
                self.assertTrue(all(l["group"]=="bolt" for l in layers))
        self.assertNotEqual(projectile.make_layers(self.recipe)[1]["points"],
                            projectile.make_layers({**self.recipe,"style":"arrow"})[1]["points"])
        self.assertEqual(len(projectile.make_layers({**self.recipe,"trail_length":0,"glow":0})),1)

    def test_alpha_and_export(self):
        result=dl.preview({"scene":self.applied(self.recipe)})
        im=Image.open(io.BytesIO(base64.b64decode(result["image"]["png_base64"])))
        alpha=im.getchannel("A")
        self.assertEqual(alpha.getpixel((2,2)),0)
        self.assertGreater(alpha.getpixel((62,48)),100)
        self.assertGreater(alpha.getpixel((44,48)),alpha.getpixel((24,48)))
        self.assertIn('ctx.clip("evenodd")',result["typescript"])
        self.assertEqual(result["typescript"].count("createLinearGradient"),3)
        self.assertFalse(result["art_approved"])
        empty=dl.preview({"scene":self.applied({**self.recipe,"opacity":0})})
        self.assertIsNone(Image.open(io.BytesIO(base64.b64decode(empty["image"]["png_base64"]))).getchannel("A").getbbox())

    def test_validation_and_budget(self):
        for change in ({"style":"unknown"},{"direction":[0,0]},{"prefix":"x"*41},
                       {"size":[12,24]},{"opacity":True},{"glow":-1},
                       {"trail_length":257},{"trail_width":0},{"trail_opacity":1.1},{"color":"bad"}):
            with self.assertRaises(ValueError):
                projectile.plan(self.scene,{**self.recipe,**change})
        with self.assertRaises(ValueError):
            projectile.plan(self.applied(self.recipe),self.recipe)
        full={**self.scene,"layers":[{"id":f"l{i}","kind":"rect","box":[0,0,1,1],
              "fill":"#000000","opacity":1,"visible":True} for i in range(dl.MAX_LAYERS - 2)]}
        with self.assertRaises(ValueError):
            projectile.plan(full,self.recipe)

    def test_worker_replay_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            ds.write(root,{"id":"mage","expected_revision":0,"scene":self.scene})
            payload={"id":"mage","expected_revision":1,"recipe":self.recipe,"note":"review projectile"}
            dw.enqueue(root,{"id":"bolt1","kind":"projectile_static","payload":payload})
            first=dw.execute(root,"bolt1","projectile_static",payload)
            dw.serve(root,once=True)
            self.assertEqual(dw.status(root,"bolt1")["status"],"completed")
            self.assertEqual(dw.result(root,"bolt1")["result"],first)
            self.assertEqual(ds.read(root,"mage")["scene"],self.applied(self.recipe))
            ds.restore(root,{"id":"mage","expected_revision":2,"source_revision":1,"note":"restore"})
            self.assertEqual(ds.read(root,"mage")["scene"],self.scene)
