import base64
import io
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from a7_dataset import drawing_lab as dl, drawing_sessions as ds, drawing_worker as dw, drawing_lighting as light

class DrawingLightingTests(unittest.TestCase):
    def setUp(self):
        self.scene={"schema":dl.SCHEMA,"width":96,"height":96,"layers":[
            {"id":"ground","kind":"rect","box":[0,0,80,80],"fill":"#cccccc","opacity":1,"visible":True},
            {"id":"armor","kind":"rect","box":[20,20,30,30],"fill":"#446688","opacity":1,"visible":True,"group":"body"}]}
        self.shadow={"schema":light.SHADOW_SCHEMA,"source":"armor","layer_id":"shadow","color":"#000000","opacity":0.5,"offset":[10,10],"receiver":"ground"}
        self.spot={"schema":light.SPOT_SCHEMA,"source":"armor","layer_id":"glint","color":"#ffffff","opacity":0.8,"center":[47,35],"radius":12}

    def apply(self,kind,recipe):
        for op in light.plan(self.scene,kind,recipe):
            ds._apply(self.scene,op)
        result=dl.preview({"scene":self.scene})
        return Image.open(io.BytesIO(base64.b64decode(result["image"]["png_base64"]))),result

    def test_shadow_order_and_pixels(self):
        im,result=self.apply("projected_shadow",self.shadow)
        self.assertEqual([l["id"] for l in self.scene["layers"]],["ground","shadow","armor"])
        self.assertEqual(self.scene["layers"][1]["box"],[30,30,30,30])
        self.assertEqual(im.getpixel((35,35))[:3],(68,102,136))
        self.assertLess(im.getpixel((55,55))[0],150)
        self.assertEqual(im.getpixel((65,65))[0],204)
        self.assertIn('ctx.clip("evenodd")',result["typescript"])

    def test_spot_clipped(self):
        im,result=self.apply("specular_spot",self.spot)
        self.assertEqual(self.scene["layers"][-1]["group"],"body")
        self.assertGreater(im.getpixel((46,35))[0],170)
        self.assertEqual(im.getpixel((54,35))[0],204)
        self.assertIn("createRadialGradient",result["typescript"])

    def test_invalid(self):
        for kind,recipe in [("projected_shadow",{**self.shadow,"receiver":"armor"}),
                            ("specular_spot",{**self.spot,"radius":0}),
                            ("specular_spot",{**self.spot,"layer_id":"ground"})]:
            with self.assertRaises(ValueError):
                light.plan(self.scene,kind,recipe)

    def test_worker_retry(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            ds.write(root,{"id":"orc","expected_revision":0,"scene":self.scene})
            payload={"id":"orc","expected_revision":1,"recipe":self.shadow,"note":"review shadow"}
            dw.enqueue(root,{"id":"shadow-job","kind":"projected_shadow","payload":payload})
            first=dw.execute(root,"shadow-job","projected_shadow",payload)
            dw.serve(root,once=True)
            self.assertEqual(dw.status(root,"shadow-job")["status"],"completed")
            self.assertEqual(dw.result(root,"shadow-job")["result"],first)
            self.assertEqual(ds.read(root,"orc")["revision"],2)
