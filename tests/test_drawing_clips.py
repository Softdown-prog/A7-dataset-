import base64
import io
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from a7_dataset import drawing_lab as dl, drawing_sessions as ds, drawing_worker as dw

def rect(ident,box,fill="#ff0000",visible=True,**extra):
    return {"id":ident,"kind":"rect","box":box,"fill":fill,"visible":visible,"opacity":1,**extra}

class DrawingClipTests(unittest.TestCase):
    def scene(self):
        return {"schema":dl.SCHEMA,"width":96,"height":96,"layers":[
            rect("background",[0,0,96,96],"#224466"),
            rect("shape",[16,16,48,48],visible=False,group="cape"),
            {"id":"hole","kind":"ellipse","box":[32,32,16,16],"fill":"#ffffff","visible":False,"opacity":1,"group":"cape"},
            rect("pattern",[8,8,72,72],group="cape",stroke={"color":"#ffffff","width":4},
                 clips=[{"id":"shape","mode":"intersect"},{"id":"hole","mode":"subtract"}])]}

    def test_render_mask_and_underlying_layer(self):
        result=dl.preview({"scene":self.scene()})
        im=Image.open(io.BytesIO(base64.b64decode(result["image"]["png_base64"])))
        self.assertEqual(im.getpixel((24,24)),(255,0,0,255))
        self.assertEqual(im.getpixel((40,40)),(34,68,102,255))
        self.assertEqual(im.getpixel((10,24)),(34,68,102,255))
        self.assertEqual(result["typescript"].count('ctx.clip("evenodd")'),2)
        self.assertIn("ctx.rect(-4096",result["typescript"])

    def test_transparent_hole(self):
        scene=self.scene()
        scene["layers"].pop(0)
        result=dl.preview({"scene":scene})
        im=Image.open(io.BytesIO(base64.b64decode(result["image"]["png_base64"])))
        self.assertEqual(im.getpixel((40,40))[3],0)
        self.assertEqual(im.getpixel((10,24))[3],0)
        self.assertEqual(im.getpixel((24,24))[3],255)

    def test_reference_validation(self):
        for clip in ({"id":"missing","mode":"intersect"},{"id":"pattern","mode":"subtract"},{"id":"shape","mode":"invalid"}):
            scene=self.scene()
            scene["layers"][-1]["clips"]=[clip]
            with self.assertRaises(ValueError):
                dl.validate(scene)

    def test_worker_transform_restore_and_reject_dangling(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            scene=self.scene()
            ds.write(root,{"id":"orc","expected_revision":0,"scene":scene})
            with self.assertRaises(ValueError):
                ds.apply_operations(root,{"id":"orc","expected_revision":1,"operations":[{"op":"remove","id":"shape"}],"note":"bad"})
            op={"op":"transform","target":{"group":"cape"},"pivot":[0,0],"translation":[5,5],"rotation_deg":0,"scale":1}
            dw.enqueue(root,{"id":"move","kind":"apply_operations","payload":{"id":"orc","expected_revision":1,"operations":[op],"note":"move cape"}})
            dw.serve(root,once=True)
            self.assertEqual(dw.status(root,"move")["status"],"completed")
            summary=ds.summary(root,"orc")
            self.assertEqual(summary["layers"][-1]["clips"],scene["layers"][-1]["clips"])
            self.assertEqual(ds.get_layer(root,"orc","shape")["layer"]["box"],[21,21,48,48])
            ds.restore(root,{"id":"orc","expected_revision":2,"source_revision":1,"note":"restore"})
            self.assertEqual(ds.read(root,"orc")["scene"],scene)
