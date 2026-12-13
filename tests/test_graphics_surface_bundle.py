import base64
import copy
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
from a7_dataset.maps import encode
from a7_dataset.batch import digest,json_bytes
from a7_dataset.graphics_core.surface_integrity import FORMATS
from a7_dataset.graphics_core import surface_bundle as bundle
from a7_dataset.graphics_core import surface_passes,surface_lighting


def fixture(lit=False):
    recipe=surface_lighting.example() if lit else surface_passes.example()
    surface=recipe["surface"] if lit else recipe
    size=surface["scene"]["size"]
    alpha=np.zeros((size,size),dtype=np.uint8)
    alpha[4:20,5:22]=255
    alpha[4,5:22]=128
    def rgba(rgb):
        image=np.zeros((size,size,4),dtype=np.uint8)
        image[alpha>0,:3]=rgb
        image[...,3]=alpha
        return image
    arrays={"beauty":rgba([100,80,50]),"albedo":rgba([90,60,50]),
            "normal":rgba([128,128,255]),"emissive":rgba([0,0,0]),
            "coverage":alpha,"height":(alpha>0).astype(np.uint16)*12345,
            "part_ids":(alpha>0).astype(np.uint8),"material_ids":(alpha>0).astype(np.uint8)}
    maps={k:encode(v) for k,v in arrays.items()}
    channels={k:{"available":True,"path":k+".png","sha256":digest(raw),"bytes":len(raw),
                 "format":FORMATS[k][0],"color_space":FORMATS[k][3]} for k,raw in maps.items()}
    channels["camera_depth"]={"available":False,"reason":"not_supported"}
    flags={"status":"review_required","art_approved":False,
           "training_approved":False,"runtime_promotion":False}
    manifest={**flags,"recipe_sha256":digest(json_bytes(surface)),
              "size":[size,size],"crop":[0,0,size,size],"origin":"top_left",
              "alpha_bbox":[5,4,22,20],"channels":channels,
              "parts":[{"code":1,"id":"part","material_code":1}],
              "materials":[{"code":1,"name":"test"}],"mask_groups":{}}
    raw=encode(rgba([120,110,80]))
    report={**flags,"recipe_sha256":digest(json_bytes(recipe)),"surface_manifest":manifest,
            "image":{"path":"lit.png","sha256":digest(raw),"bytes":len(raw),"format":"RGBA8"}}
    expected={"recipe_sha256":digest(json_bytes(recipe)),
              "channels":{k:digest(v) for k,v in maps.items()}}
    if lit:
        expected["channels"]["lit"]=digest(raw)
    return recipe,manifest,maps,report,raw,expected


class BundleTests(unittest.TestCase):
    def test_static_zip_receipts_and_determinism(self):
        for lit in (False,True):
            recipe,m,maps,report,raw,expected=fixture(lit)
            producer=surface_lighting if lit else surface_passes
            response=(report,raw,maps) if lit else (m,maps)
            with patch.object(producer,"build",return_value=response) as mocked:
                manifest,archive=bundle.build(recipe,expected)
                again=bundle.build(recipe,expected)[1]
                self.assertEqual(mocked.call_count,2)
            self.assertEqual(archive,again)
            with ZipFile(BytesIO(archive)) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(json.loads(z.read("bundle.json")),manifest)
                self.assertEqual(set(z.namelist()),set(manifest["files"])|{"bundle.json"})
                self.assertEqual(z.read("recipe.json"),json_bytes(recipe))
                for name,entry in manifest["files"].items():
                    data=z.read(name)
                    self.assertEqual(entry,{"bytes":len(data),"sha256":digest(data)})
                for name,value in maps.items():
                    self.assertEqual(z.read(name+".png"),value)
                self.assertEqual("lit.png" in z.namelist(),lit)
                if lit:
                    self.assertEqual(z.read("surface.json"),json_bytes(recipe["surface"]))
                    self.assertEqual(z.read("lit.png"),raw)
                self.assertNotIn("camera_depth.png",z.namelist())
                self.assertFalse(manifest["training_approved"])

    def test_reject_stale_preview_and_bad_receipt(self):
        recipe,m,maps,_,_,expected=fixture()
        with patch.object(surface_passes,"build",return_value=(m,maps)) as mocked:
            stale=copy.deepcopy(expected)
            stale["recipe_sha256"]="0"*64
            with self.assertRaises(ValueError):
                bundle.build(recipe,stale)
            mocked.assert_not_called()
            stale=copy.deepcopy(expected)
            stale["channels"]["height"]="0"*64
            with self.assertRaises(ValueError):
                bundle.build(recipe,stale)
            bad=copy.deepcopy(m)
            bad["channels"]["height"]["path"]="../height.png"
            mocked.return_value=(bad,maps)
            with self.assertRaises(ValueError):
                bundle.build(recipe,expected)
            mocked.return_value=(m,maps)
            with patch.object(bundle,"MAX_BYTES",1),self.assertRaises(ValueError):
                bundle.build(recipe,expected)

    def test_panel_auth_and_transport(self):
        from a7_dataset import panel
        recipe,m,maps,_,_,expected=fixture()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="local-test-token-1234567890"
            client=panel.create_app(root,token).test_client()
            url="/api/v1/graphics-bundle"
            data={"recipe":recipe,"expected":expected}
            self.assertEqual(client.post(url,json=data).status_code,401)
            headers={"Authorization":"Bearer "+token}
            with patch.object(surface_passes,"build",return_value=(m,maps)):
                response=client.post(url,json=data,headers=headers)
            self.assertEqual(response.status_code,200)
            p=response.json["archive"]
            raw=base64.b64decode(p["base64"],validate=True)
            self.assertEqual(len(raw),p["bytes"])
            self.assertEqual(digest(raw),p["sha256"])
            self.assertIn(b'id="gmDownloadBundle"',client.get("/").data)
            self.assertFalse(root.exists())

    def test_real_skia_preview_parity(self):
        if not surface_passes.capabilities()["available"]:
            self.skipTest("optional Skia unavailable")
        recipe=surface_lighting.example()
        recipe["surface"]["scene"]["size"]=64
        preview=surface_lighting.inspect(recipe)
        expected={"recipe_sha256":preview["manifest"]["recipe_sha256"],
                  "channels":{k:p["sha256"] for k,p in preview["images"].items()}}
        _,raw=bundle.build(recipe,expected)
        with ZipFile(BytesIO(raw)) as z:
            for key,p in preview["images"].items():
                self.assertEqual(z.read(key+".png"),base64.b64decode(p["png_base64"]))
