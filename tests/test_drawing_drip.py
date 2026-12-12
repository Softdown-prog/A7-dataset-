import base64
import io
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from a7_dataset import drawing_lab as dl, drawing_sessions as ds, drawing_worker as dw, drawing_drip as drip


class DrawingDripTests(unittest.TestCase):
    def setUp(self):
        self.source={"id":"body","kind":"rect","box":[24,16,48,24],"fill":"#69b74d",
                     "opacity":.74,"visible":True,"group":"slime"}
        self.scene={"schema":dl.SCHEMA,"width":96,"height":96,"layers":[self.source]}
        self.recipe={"schema":drip.SCHEMA,"layer_id":"drop","source":"body",
                     "attachment":[48,36],"gravity":[0,1],"length":30,"width":12,
                     "viscosity":.6,"translucency":.4,"color":"#69b74d","light":[-1,-1]}

    def applied(self,recipe):
        import copy
        scene=copy.deepcopy(self.scene)
        for op in drip.plan(scene,recipe):
            ds._apply(scene,op)
        return scene

    def image(self,scene):
        result=dl.preview({"scene":scene})
        return Image.open(io.BytesIO(base64.b64decode(result["image"]["png_base64"]))),result

    def test_adhesion_and_no_double_alpha(self):
        scene=self.applied(self.recipe)
        layer=scene["layers"][1]
        self.assertEqual(scene["layers"][0],self.source)
        self.assertEqual(layer["clips"],[{"id":"body","mode":"subtract"}])
        self.assertEqual(layer["group"],"slime")
        self.assertEqual(layer["segments"][-1][-2:],layer["start"])
        before,_=self.image(self.scene)
        after,result=self.image(scene)
        self.assertEqual(before.getpixel((48,36)),after.getpixel((48,36)))
        self.assertGreater(after.getpixel((48,59))[3],100)
        self.assertEqual(after.getpixel((30,59))[3],0)
        self.assertIn('ctx.clip("evenodd")',result["typescript"])

    def test_detached_direction_and_viscosity(self):
        recipe={**self.recipe,"source":None,"gravity":[1,0]}
        layer=drip.make_layer(recipe)
        self.assertEqual(layer["start"],[48,36])
        self.assertEqual(layer["segments"][2][-2:],[78,36])
        self.assertEqual(layer["segments"][-1][-2:],layer["start"])
        self.assertNotEqual(layer["segments"],drip.make_layer({**recipe,"viscosity":0})["segments"])
        self.assertEqual(drip.make_layer(recipe),layer)
        self.assertNotIn("clips",drip.plan(self.scene,recipe)[0]["layer"])

    def test_invalid_recipes(self):
        for changes in ({"source":"missing"},{"attachment":[2,2]},{"gravity":[0,0]},
                        {"length":6,"width":12},{"viscosity":2},{"length":16,"attachment":[48,18]},
                        {"layer_id":"body"},{"color":"invalid"}):
            with self.assertRaises(ValueError):
                drip.plan(self.scene,{**self.recipe,**changes})

    def test_worker_replay_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            ds.write(root,{"id":"monster","expected_revision":0,"scene":self.scene})
            payload={"id":"monster","expected_revision":1,"recipe":self.recipe,"note":"review drip"}
            dw.enqueue(root,{"id":"drip1","kind":"drip_static","payload":payload})
            first=dw.execute(root,"drip1","drip_static",payload)
            dw.serve(root,once=True)
            self.assertEqual(dw.status(root,"drip1")["status"],"completed")
            self.assertEqual(dw.result(root,"drip1")["result"],first)
            self.assertEqual(ds.read(root,"monster")["scene"],self.applied(self.recipe))
            ds.restore(root,{"id":"monster","expected_revision":2,"source_revision":1,"note":"restore"})
            self.assertEqual(ds.read(root,"monster")["scene"],self.scene)
