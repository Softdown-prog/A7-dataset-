"""Four real CPU projections and receipt integrity, without persistent writes."""
import base64
import copy
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from a7_dataset import foundation_extrusion_preview as preview, foundation_geometry
from a7_dataset.volume_engine.volumetric import mesh, render
from test_foundation_extrusion import source


class FoundationExtrusionPreviewTests(unittest.TestCase):
    def test_atlas_matches_native_four_views(self):
        data={"source":source("ellipse"),"size":48,"supersample":2}
        before=copy.deepcopy(data)
        r=preview.preview(data)
        self.assertEqual(data,before)
        self.assertEqual(r,preview.preview(before))
        p=r["atlas"]
        raw=base64.b64decode(p["base64"],validate=True)
        self.assertEqual(len(raw),p["bytes"])
        self.assertEqual(foundation_geometry.digest(raw),p["sha256"])
        recipe=r["extrusion"]["recipe"]
        triangles=mesh(recipe)
        with Image.open(BytesIO(raw)) as atlas:
            self.assertEqual((atlas.mode,atlas.size),("RGBA",(96,96)))
            for i,v in enumerate(r["views"]):
                self.assertEqual(v["direction"],preview.ORDER[i])
                x,y,w,h=v["rect"]
                tile=atlas.crop((x,y,x+w,y+h))
                expected=render(recipe,triangles,v["direction"],48,supersample=2)
                self.assertEqual(tile.tobytes(),expected.tobytes())
                self.assertIsNotNone(v["alpha_bbox"])
        self.assertEqual(r["request"],before)
        self.assertFalse(r["art_approved"])
        self.assertFalse(r["training_approved"])
        self.assertFalse(r["runtime_promotion"])

    def test_invalid_request_rejected_before_render(self):
        data={"source":source(),"size":32,"supersample":1}
        for bad in (dict(data,size=True),dict(data,size=1025),dict(data,supersample=4),
                    dict(data,size=1024,supersample=3),dict(data,output="elsewhere"),
                    dict(data,source=dict(data["source"],region={})),dict(data,source=source("segment"))):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    preview.preview(bad)

    def test_authenticated_preview_and_capability(self):
        from a7_dataset import panel
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="foundation-extrusion-preview-token"
            client=panel.create_app(root,token).test_client()
            headers={"Authorization":"Bearer "+token}
            data={"source":source(),"size":32,"supersample":1}
            url="/api/v1/foundation-extrusion-preview"
            self.assertEqual(client.post(url,json=data).status_code,401)
            res=client.post(url,json=data,headers=headers)
            self.assertEqual(res.status_code,200)
            self.assertEqual(res.json,preview.preview(data))
            self.assertEqual(client.get("/api/v1/capabilities",headers=headers).json["foundation_extrusion_preview"],
                             preview.capabilities())
            self.assertFalse(root.exists())
