import base64
import io
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from a7_dataset import drawing_lab as dl, drawing_sessions as ds


class DrawingStyleTests(unittest.TestCase):
    def scene(self):
        return {"schema":dl.SCHEMA,"width":96,"height":96,"layers":[
            {"id":"cape","kind":"rect","box":[16,16,64,64],"fill":"#664433","opacity":1,"visible":True}]}

    def gradient(self):
        return {"start":[16,16],"end":[80,16],"stops":[{"offset":0,"color":"#ffffff"},{"offset":1,"color":"#000000"}]}

    def test_gradient_and_stroke(self):
        scene=self.scene()
        scene["layers"][0].update(gradient=self.gradient(),stroke={"color":"#ff0000","width":4})
        result=dl.preview({"scene":scene})
        image=Image.open(io.BytesIO(base64.b64decode(result["image"]["png_base64"])))
        self.assertGreater(image.getpixel((24,48))[0],image.getpixel((72,48))[0])
        red,green,blue,alpha=image.getpixel((16,48))
        self.assertGreater(red,240)
        self.assertLess(green,20)
        self.assertEqual(image.getpixel((0,0))[3],0)
        self.assertIn("createLinearGradient",result["typescript"])
        self.assertIn("ctx.stroke()",result["typescript"])
        self.assertEqual(result,dl.preview({"scene":scene}))

    def test_invalid_style(self):
        scene=self.scene()
        layer=scene["layers"][0]
        layer["gradient"]=self.gradient()
        layer["gradient"]["end"]=layer["gradient"]["start"]
        with self.assertRaises(ValueError):
            dl.validate(scene)
        layer["gradient"]=None
        layer["stroke"]={"color":"#ffffff","width":0}
        with self.assertRaises(ValueError):
            dl.validate(scene)

    def test_edit_and_restore_style(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            ds.write(root,{"id":"orc","expected_revision":0,"scene":self.scene()})
            ds.apply_operations(root,{"id":"orc","expected_revision":1,"operations":[{"op":"update","id":"cape","changes":{"gradient":self.gradient()}}],"note":"light"})
            self.assertTrue(ds.summary(root,"orc")["layers"][0]["has_gradient"])
            ds.apply_operations(root,{"id":"orc","expected_revision":2,"operations":[{"op":"update","id":"cape","changes":{"gradient":None}}],"note":"flat"})
            self.assertFalse(ds.summary(root,"orc")["layers"][0]["has_gradient"])
            ds.restore(root,{"id":"orc","expected_revision":3,"source_revision":2,"note":"restore light"})
            self.assertTrue(ds.summary(root,"orc")["layers"][0]["has_gradient"])
