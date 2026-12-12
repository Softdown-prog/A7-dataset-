import base64
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from a7_dataset import panel
from a7_dataset.batch import digest
from a7_dataset.graphics_core import surface_lighting as lighting


class GraphicsMapsStudioTests(unittest.TestCase):
    def test_inspect_preserves_all_native_bytes(self):
        maps={name:("raw-"+name).encode() for name in
              ("beauty","albedo","normal","height","emissive","coverage","part_ids","material_ids")}
        lit=b"raw-lit"
        channels={name:{"available":True,"format":"L16" if name=="height" else "RGBA8",
                        "bytes":len(raw),"sha256":digest(raw)} for name,raw in maps.items()}
        channels["camera_depth"]={"available":False,"reason":"not_supported"}
        report={"surface_manifest":{"channels":channels},"image":{"bytes":len(lit),"sha256":digest(lit)}}
        request=lighting.example()
        with patch.object(lighting,"build",return_value=(report,lit,maps)) as build:
            value=panel.route(None,"POST","/api/v1/graphics-lighting-inspect",request)
            build.assert_called_once_with(request)
        self.assertEqual(value["schema"],"A7_GRAPHICS_LIGHTING_INSPECTION_V1")
        self.assertEqual(value["manifest"],report)
        self.assertEqual(set(value["images"]),set(maps)|{"lit"})
        for name,raw in {**maps,"lit":lit}.items():
            self.assertEqual(base64.b64decode(value["images"][name]["png_base64"]),raw)
        self.assertEqual(value["images"]["height"]["format"],"L16")

    def test_panel_template_auth_and_mount_prefix(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="local-test-token-1234567890"
            client=panel.create_app(root,token).test_client()
            page=client.get("/",environ_overrides={"SCRIPT_NAME":"/dataset-forge"})
            self.assertEqual(page.status_code,200)
            for ident in ("graphicsMapsStudio","gmInputs","gmRecipe","gmRender","gmLeft","gmRight",
                          "gmDownloadRecipe","gmDownloadManifest"):
                self.assertIn(('id="'+ident+'"').encode(),page.data)
            self.assertIn(b'/dataset-forge/api/v1/',page.data)
            self.assertNotIn(token.encode(),page.data)
            self.assertEqual(client.post("/api/v1/graphics-lighting-inspect",json={}).status_code,401)
            headers={"Authorization":"Bearer "+token}
            self.assertEqual(client.post("/api/v1/graphics-lighting-inspect",headers=headers,json={}).status_code,400)
            self.assertEqual(client.get("/api/v1/capabilities",headers=headers).json["graphics_lighting"]
                             ["inspectionSchema"],"A7_GRAPHICS_LIGHTING_INSPECTION_V1")
            self.assertFalse(root.exists())
