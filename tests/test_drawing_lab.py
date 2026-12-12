import base64
import io
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from a7_dataset import drawing_lab, panel


class DrawingLabTests(unittest.TestCase):
    def scene(self):
        return {"schema":drawing_lab.SCHEMA,"width":96,"height":96,"layers":[
            {"id":"body","kind":"ellipse","fill":"#55aa66","opacity":1,"visible":True,"box":[16,16,64,64]},
            {"id":"hidden","kind":"rect","fill":"#ffffff","opacity":1,"visible":False,"box":[0,0,96,96]}]}

    def test_preview_and_export(self):
        scene=self.scene()
        result=drawing_lab.preview({"scene":scene})
        self.assertEqual(result,drawing_lab.preview({"scene":scene}))
        self.assertFalse(result["training_approved"])
        self.assertFalse(result["art_approved"])
        im=Image.open(io.BytesIO(base64.b64decode(result["image"]["png_base64"])))
        self.assertEqual((im.mode,im.size),("RGBA",(96,96)))
        self.assertEqual(im.getpixel((0,0))[3],0)
        self.assertEqual(im.getpixel((48,48)),(85,170,102,255))
        self.assertIn("CanvasRenderingContext2D",result["typescript"])
        self.assertNotIn("#ffffff",result["typescript"])

    def test_invalid_scene(self):
        s=self.scene()
        s["layers"][1]["id"]="body"
        with self.assertRaises(ValueError):
            drawing_lab.preview({"scene":s})

    def test_panel_mount_auth_and_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="local-test-token-1234567890"
            client=panel.create_app(root,token).test_client()
            page=client.get("/drawing-lab",environ_overrides={"SCRIPT_NAME":"/forge"})
            self.assertEqual(page.status_code,200)
            self.assertIn(b"/forge/drawing-lab.js",page.data)
            self.assertNotIn(b"/forge/app.js",page.data)
            self.assertIn(b"/drawing-lab",client.get("/").data)
            for name, mime in (
                ("app.js", "javascript"), ("style.css", "text/css"),
                ("drawing-lab.js", "javascript"), ("drawing-lab.css", "text/css"),
            ):
                with self.subTest(asset=name), client.get("/"+name) as asset:
                    self.assertEqual(asset.status_code,200)
                    self.assertIn(mime,asset.mimetype)
            self.assertEqual(client.get("/drawing-lab.txt").status_code,404)
            endpoint="/api/v1/drawing-lab/preview"
            self.assertEqual(client.post(endpoint,json={"scene":self.scene()}).status_code,401)
            headers={"Authorization":"Bearer "+token}
            self.assertEqual(client.post(endpoint,headers=headers,json={"scene":self.scene()}).status_code,200)
            self.assertEqual(client.post(endpoint,headers=headers,json={"scene":{}}).status_code,400)
            self.assertFalse(root.exists())
