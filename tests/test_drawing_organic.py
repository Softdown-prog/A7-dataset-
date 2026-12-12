import base64
import io
import math
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from a7_dataset import drawing_lab as dl, drawing_sessions as ds, drawing_worker as dw, drawing_organic as organic


class OrganicTubeTests(unittest.TestCase):
    def setUp(self):
        self.scene={"schema":dl.SCHEMA,"width":96,"height":96,"layers":[]}
        self.recipe={"schema":organic.SCHEMA,"layer_id":"arm","start":[24,48],"end":[64,48],
                     "radii":[12,8],"fill":"#88aa66","light":[0,0,1],"ambient":0.25}

    def test_shape_and_lighting(self):
        layer=organic.make_layer(self.recipe)
        self.assertEqual(layer["start"],[24,60])
        self.assertEqual(len(layer["segments"]),6)
        self.assertEqual(layer["segments"][-1][-2:],layer["start"])
        self.assertEqual(layer["gradient"]["stops"][6]["color"],self.recipe["fill"])
        self.assertEqual(layer["gradient"]["stops"][0]["color"],layer["gradient"]["stops"][-1]["color"])
        self.assertEqual(organic.make_layer(self.recipe),layer)
        result=dl.preview({"scene":{**self.scene,"layers":[layer]}})
        im=Image.open(io.BytesIO(base64.b64decode(result["image"]["png_base64"])))
        self.assertEqual(im.getpixel((0,0))[3],0)
        self.assertEqual(im.getpixel((32,48))[3],255)
        self.assertGreater(im.getpixel((32,48))[0],im.getpixel((32,57))[0])
        self.assertIn("createLinearGradient",result["typescript"])

    def test_direction_and_taper(self):
        recipe={**self.recipe,"start":[48,20],"end":[48,65],"light":[-1,0,1]}
        layer=organic.make_layer(recipe)
        self.assertEqual(layer["start"],[36,20])
        self.assertEqual(layer["segments"][0][-2:],[40,65])
        stops=layer["gradient"]["stops"]
        self.assertGreater(int(stops[-1]["color"][1:3],16),int(stops[0]["color"][1:3],16))

    def test_reject_degenerate_or_duplicate(self):
        for changes in ({"end":[24,48]},{"radii":[0,8]},{"light":[0,0,0]},{"ambient":2}):
            with self.assertRaises(ValueError):
                organic.make_layer({**self.recipe,**changes})
        with self.assertRaises(ValueError):
            organic.plan({**self.scene,"layers":[organic.make_layer(self.recipe)]},self.recipe)

    def test_persistent_worker_retry(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            ds.write(root,{"id":"orc","expected_revision":0,"scene":self.scene})
            payload={"id":"orc","expected_revision":1,"recipe":self.recipe,"note":"next hand"}
            job={"id":"arm-job","kind":"organic_tube","payload":payload}
            self.assertEqual(dw.enqueue(root,job)["status"],"queued")
            first=dw.execute(root,"arm-job","organic_tube",payload)
            self.assertEqual(first["revision"],2)
            self.assertTrue(dw.serve(root,once=True))
            self.assertEqual(dw.result(root,"arm-job")["result"],first)
            self.assertEqual(ds.read(root,"orc")["revision"],2)
            self.assertEqual(ds.get_layer(root,"orc","arm")["layer"],organic.make_layer(self.recipe))
