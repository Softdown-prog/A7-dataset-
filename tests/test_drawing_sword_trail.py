import base64
import copy
import io
import math
import tempfile
import unittest
from pathlib import Path
from PIL import Image

from a7_dataset import drawing_lab as dl, drawing_sessions as ds, drawing_worker as dw, drawing_sword_trail as trail


class DrawingSwordTrailTests(unittest.TestCase):
    def setUp(self):
        self.scene={"schema":dl.SCHEMA,"width":96,"height":96,"layers":[]}
        self.recipe={"schema":trail.SCHEMA,"prefix":"slash",
                     "path":{"center":[48,48],"radius":24,"start_deg":0,"sweep_deg":90},
                     "width":[4,12],"color":"#79bdff","opacity":.85,"fade":1,"glow":.8}

    def applied(self,recipe):
        scene=copy.deepcopy(self.scene)
        for op in trail.plan(scene,recipe):
            ds._apply(scene,op)
        return scene

    def test_geometry_and_direction(self):
        layers=trail.make_layers(self.recipe)
        self.assertEqual(layers,trail.make_layers(self.recipe))
        self.assertEqual(len(layers),2)
        points=layers[0]["points"]
        self.assertEqual(len(points),64)
        self.assertEqual(points[0],[74,48])
        self.assertEqual(points[-1],[70,48])
        self.assertEqual(points[31],[48,78])
        self.assertEqual(points[32],[48,66])
        self.assertEqual(layers[1]["clips"],[{"id":"slash_body","mode":"intersect"}])
        reverse=trail.make_layers({**self.recipe,"path":{**self.recipe["path"],"sweep_deg":-90}})
        self.assertEqual(reverse[0]["points"][31],[48,18])
        self.assertEqual(len(trail.make_layers({**self.recipe,"glow":0})),1)
        self.assertTrue(all(l["group"]=="slash" for l in layers))

    def test_render_fade_and_export(self):
        result=dl.preview({"scene":self.applied(self.recipe)})
        im=Image.open(io.BytesIO(base64.b64decode(result["image"]["png_base64"])))
        alpha=im.getchannel("A")
        self.assertEqual(alpha.getpixel((48,48)),0)
        self.assertEqual(alpha.getpixel((2,2)),0)
        def at(angle):
            a=math.radians(angle)
            return alpha.getpixel((round(48+24*math.cos(a)),round(48+24*math.sin(a))))
        self.assertGreater(at(75),at(15))
        self.assertGreater(at(75),100)
        self.assertIn('ctx.clip("evenodd")',result["typescript"])
        self.assertEqual(result["typescript"].count("createLinearGradient"),2)
        self.assertFalse(result["art_approved"])

    def test_validation_and_budget(self):
        for change in ({"prefix":"x"*41},{"width":[0,12]},{"width":[4,25]},
                       {"fade":1.1},{"glow":-1},{"opacity":True},{"color":"bad"},
                       {"path":{**self.recipe["path"],"sweep_deg":180}},
                       {"path":{**self.recipe["path"],"radius":0}}):
            with self.assertRaises(ValueError):
                trail.plan(self.scene,{**self.recipe,**change})
        with self.assertRaises(ValueError):
            trail.plan(self.applied(self.recipe),self.recipe)
        full={**self.scene,"layers":[{"id":f"l{i}","kind":"rect","box":[0,0,1,1],
              "fill":"#000000","opacity":1,"visible":True} for i in range(dl.MAX_LAYERS - 1)]}
        with self.assertRaises(ValueError):
            trail.plan(full,self.recipe)

    def test_worker_replay_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            ds.write(root,{"id":"knight","expected_revision":0,"scene":self.scene})
            payload={"id":"knight","expected_revision":1,"recipe":self.recipe,"note":"review slash"}
            dw.enqueue(root,{"id":"slash1","kind":"sword_trail_static","payload":payload})
            first=dw.execute(root,"slash1","sword_trail_static",payload)
            dw.serve(root,once=True)
            self.assertEqual(dw.status(root,"slash1")["status"],"completed")
            self.assertEqual(dw.result(root,"slash1")["result"],first)
            self.assertEqual(ds.read(root,"knight")["scene"],self.applied(self.recipe))
            ds.restore(root,{"id":"knight","expected_revision":2,"source_revision":1,"note":"restore"})
            self.assertEqual(ds.read(root,"knight")["scene"],self.scene)
