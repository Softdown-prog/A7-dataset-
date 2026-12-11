import base64
from io import BytesIO
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image

from a7_dataset.batch import digest
from a7_dataset.geometry import PROFILES
from a7_dataset.panel import capabilities, create_app, preset
from a7_dataset.panel_attachments import resize_attached


class PanelAttachmentTests(unittest.TestCase):
    def recipe(self):
        return preset(dict(profile="estudo-de-encaixes", family="staff-study", seed=729, size=96))

    def test_translation_changes_neither_child_size_nor_child_spacing(self):
        before = self.recipe()
        after = resize_attached(before, "haste", {"ry": .57})
        a, b = [{p["id"]:p["primitive"] for p in rec["parts"]} for rec in (before,after)]
        self.assertEqual(a["haste"]["ry"],.47)
        self.assertEqual(b["haste"]["ry"],.57)
        self.assertEqual(a["haste"]["center"],b["haste"]["center"])
        self.assertLess(b["coroa"]["center"][1],a["coroa"]["center"][1])
        self.assertLess(b["orbe"]["center"][1],a["orbe"]["center"][1])
        for key in ("rx","ry","angle"):
            self.assertEqual(a["orbe"][key],b["orbe"][key])
            self.assertEqual(a["coroa"][key],b["coroa"][key])
        self.assertAlmostEqual(b["orbe"]["center"][1]-b["coroa"]["center"][1],
                               a["orbe"]["center"][1]-a["coroa"]["center"][1])
        self.assertEqual(before,resize_attached(before,"haste",{"ry":.47}))
        self.assertFalse(any("staff-study" in p for p in PROFILES.values()))
        self.assertNotIn("estudo-de-encaixes",capabilities()["generation_profiles"])

    def test_api_contact_replay_masks_and_rejections(self):
        def pixels(payload,mode):
            raw=base64.b64decode(payload["png_base64"],validate=True)
            self.assertEqual(digest(raw),payload["sha256"])
            return np.array(Image.open(BytesIO(raw)).convert(mode))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="local-test-token-anchors-12345"
            client=create_app(root,token).test_client()
            headers={"Authorization":"Bearer "+token}
            api="/api/v1/resize-attached"
            req={"recipe":self.recipe(),"part":"haste","radii":{"ry":.57}}
            self.assertEqual(client.post(api,json=req).status_code,401)
            response=client.post(api,json=req,headers=headers)
            self.assertEqual(response.status_code,200)
            p=response.json
            self.assertFalse(p["training_approved"])
            rgba=pixels(p["image"],"RGBA")
            masks=[pixels(p["maps"][f"part-{i}"],"L") for i in (1,2,3)]
            self.assertTrue(np.array_equal(np.maximum.reduce(masks),rgba[:,:,3]))
            self.assertTrue(all(np.any(m) for m in masks))
            self.assertEqual(client.post("/api/v1/preview",headers=headers,
                json={"recipe":p["recipe"]}).json,p)
            for invalid in ({"ry":.85},{"rx":True},{"angle":.1},{"ry":.01}):
                self.assertEqual(client.post(api,json={**req,"radii":invalid},headers=headers).status_code,400)
            child=resize_attached(req["recipe"],"coroa",{"ry":.19})
            self.assertEqual(child["sockets"][0],req["recipe"]["sockets"][0])
            self.assertFalse(root.exists())
