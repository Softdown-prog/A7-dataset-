import base64
import io
import tempfile
import unittest
from collections import deque
from pathlib import Path
from PIL import Image

from a7_dataset import drawing_lab as dl, drawing_sessions as ds, drawing_worker as dw, drawing_slime as slime


class DrawingSlimeTests(unittest.TestCase):
    def setUp(self):
        self.scene={"schema":dl.SCHEMA,"width":96,"height":96,"layers":[]}
        self.recipe={"schema":slime.SCHEMA,"layer_id":"body","center":[48,48],"size":[55,39],
                     "color":"#69b74d","seed":42,"lobes":4,"viscosity":.65,
                     "surface_tension":.55,"translucency":.4,"light":[-1,-1]}

    def test_shape_and_seed(self):
        layer=slime.make_layer(self.recipe)
        self.assertEqual(len(layer["points"]),64)
        self.assertEqual(layer,slime.make_layer(self.recipe))
        for change in ({"seed":43},{"lobes":3},{"viscosity":0},{"surface_tension":1}):
            self.assertNotEqual(layer["points"],slime.make_layer({**self.recipe,**change})["points"])
        self.assertEqual(layer["opacity"],.74)
        self.assertEqual(slime.make_layer({**self.recipe,"translucency":0})["opacity"],1)

    def test_render_continuity_and_transparency(self):
        layer=slime.plan(self.scene,self.recipe)[0]["layer"]
        result=dl.preview({"scene":{**self.scene,"layers":[layer]}})
        im=Image.open(io.BytesIO(base64.b64decode(result["image"]["png_base64"])))
        alpha=im.getchannel("A")
        self.assertEqual(alpha.getpixel((2,2)),0)
        self.assertGreater(alpha.getpixel((48,48)),100)
        self.assertLessEqual(alpha.getpixel((48,48)),190)
        active={(x,y) for y in range(96) for x in range(96) if alpha.getpixel((x,y))>=80}
        seen={(48,48)}
        queue=deque(seen)
        while queue:
            x,y=queue.popleft()
            for p in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
                if p in active and p not in seen:
                    seen.add(p)
                    queue.append(p)
        self.assertEqual(seen,active)
        self.assertIn("createRadialGradient",result["typescript"])
        self.assertFalse(result["art_approved"])

    def test_validation(self):
        for change in ({"size":[1,40]},{"lobes":7},{"seed":True},{"viscosity":-1},
                       {"light":[0,0]},{"translucency":1.1},{"center":[1024,1024]}):
            with self.assertRaises(ValueError):
                slime.plan(self.scene,{**self.recipe,**change})
        with self.assertRaises(ValueError):
            slime.plan({**self.scene,"layers":[slime.make_layer(self.recipe)]},self.recipe)

    def test_worker_retry_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            ds.write(root,{"id":"monster","expected_revision":0,"scene":self.scene})
            payload={"id":"monster","expected_revision":1,"recipe":self.recipe,"note":"review slime"}
            dw.enqueue(root,{"id":"slime1","kind":"slime_static","payload":payload})
            first=dw.execute(root,"slime1","slime_static",payload)
            dw.serve(root,once=True)
            self.assertEqual(dw.status(root,"slime1")["status"],"completed")
            self.assertEqual(dw.result(root,"slime1")["result"],first)
            self.assertEqual(ds.read(root,"monster")["scene"]["layers"],[slime.make_layer(self.recipe)])
            ds.restore(root,{"id":"monster","expected_revision":2,"source_revision":1,"note":"restore"})
            self.assertEqual(ds.read(root,"monster")["scene"],self.scene)
