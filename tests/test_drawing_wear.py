import base64
import copy
import io
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from a7_dataset import drawing_lab as dl, drawing_sessions as ds, drawing_worker as dw, drawing_wear as wear


class DrawingWearTests(unittest.TestCase):
    def setUp(self):
        self.scene={"schema":dl.SCHEMA,"width":96,"height":96,"layers":[
            {"id":"plate","kind":"ellipse","box":[16,16,64,64],"fill":"#8899aa","opacity":1,"visible":True,"group":"shield"},
            {"id":"metal_11","kind":"rect","box":[18,18,60,60],"fill":"#778899","opacity":.2,"visible":True,"clips":[{"id":"plate","mode":"intersect"}]},
            {"id":"top","kind":"rect","box":[42,42,12,12],"fill":"#ff0000","opacity":1,"visible":True}]}
        self.recipe={"schema":wear.SCHEMA,"source":"plate","above":"metal_11","prefix":"wear",
                     "pattern":"crack","seed":42,"count":8,"strength":.8,"size":15,"angle_deg":30}

    def apply(self,recipe):
        scene=copy.deepcopy(self.scene)
        for op in wear.plan(scene,recipe):
            ds._apply(scene,op)
        return scene

    def test_patterns_deterministic_and_clipped(self):
        hashes=set()
        for pattern in wear.PATTERNS:
            with self.subTest(pattern=pattern):
                recipe={**self.recipe,"pattern":pattern}
                scene=self.apply(recipe)
                self.assertEqual(scene,self.apply(recipe))
                self.assertEqual(scene["layers"][:2],self.scene["layers"][:2])
                self.assertEqual(scene["layers"][-1],self.scene["layers"][-1])
                accents=scene["layers"][2:-1]
                self.assertEqual(len(accents),8)
                self.assertTrue(all(l["group"]=="shield" and l["clips"]==[{"id":"plate","mode":"intersect"}] for l in accents))
                result=dl.preview({"scene":scene})
                hashes.add(result["image"]["sha256"])
                im=Image.open(io.BytesIO(base64.b64decode(result["image"]["png_base64"])))
                self.assertEqual(im.getpixel((17,17))[3],0)
                self.assertEqual(im.getpixel((48,48)),(255,0,0,255))
                self.assertIn('ctx.clip("evenodd")',result["typescript"])
                if pattern=="stain":
                    self.assertIn("createRadialGradient",result["typescript"])
        self.assertEqual(len(hashes),4)

    def test_anchor_and_invalid(self):
        scene=self.apply({**self.recipe,"above":None})
        self.assertEqual(scene["layers"][1]["id"],"wear_00")
        self.assertEqual(scene["layers"][-2]["id"],"metal_11")
        for changes in ({"above":"top"},{"count":25},{"size":0},{"strength":1.1},{"pattern":"unknown"},{"seed":True}):
            with self.assertRaises(ValueError):
                wear.plan(self.scene,{**self.recipe,**changes})
        with self.assertRaises(ValueError):
            wear.plan(self.apply(self.recipe),self.recipe)

    def test_worker_retry_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            ds.write(root,{"id":"shield","expected_revision":0,"scene":self.scene})
            payload={"id":"shield","expected_revision":1,"recipe":self.recipe,"note":"review wear"}
            dw.enqueue(root,{"id":"wear1","kind":"wear_pass","payload":payload})
            first=dw.execute(root,"wear1","wear_pass",payload)
            dw.serve(root,once=True)
            self.assertEqual(dw.status(root,"wear1")["status"],"completed")
            self.assertEqual(dw.result(root,"wear1")["result"],first)
            self.assertEqual(ds.read(root,"shield")["scene"],self.apply(self.recipe))
            ds.restore(root,{"id":"shield","expected_revision":2,"source_revision":1,"note":"restore"})
            self.assertEqual(ds.read(root,"shield")["scene"],self.scene)
