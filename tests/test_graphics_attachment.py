import base64
import copy
import hashlib
import json
from io import BytesIO
import tempfile
import unittest

from PIL import Image
from a7_dataset import panel
from a7_dataset.graphics_core import capabilities
from a7_dataset.graphics_core.attachment import SCHEMA, apply
from a7_dataset.graphics_core.examples import layer, linear, solid


def box(x, y, w, h):
    return [["M", x, y], ["L", x+w, y], ["L", x+w, y+h],
            ["L", x, y+h], ["Z"]]


def request():
    palm, plug = (.25, .25), (.5, .5)
    surface = linear([.25,.25], [.27,.28], [[100,60,20,255], [200,100,30,255]])
    tool = linear([.5,.5], [.56,.5], [[20,50,70,255], [60,90,130,255]])
    return {
        "schema": SCHEMA,
        "scene": {"schema": "A7_GRAPHICS_SCENE_V1", "size": 128, "layers": [
            layer("palm", box(*palm,.14,.14), surface),
            layer("tool", box(*plug,.2,.11), tool, clip=box(*plug,.2,.11)),
            layer("fingers", box(*palm,.045,.045), solid(245,80,20)),
            layer("body", box(.75,.75,.06,.05), solid(8,180,16)),
        ]},
        "parent_layers": ["fingers", "palm"],
        "child_layers": ["tool"],
        "socket": list(palm), "plug": list(plug),
        "pose": {"rotation_deg": 90, "pivot": [0,0], "translation": [.65,.15]},
    }


class GraphicsAttachmentTests(unittest.TestCase):
    def test_moves_anchor_paths_clips_gradients_without_reordering(self):
        raw = request()
        original = copy.deepcopy(raw)
        scene, anchor = apply(raw)
        self.assertEqual(raw, original)
        self.assertEqual(anchor, [.4,.4])
        self.assertEqual([l["id"] for l in scene["layers"]], ["palm","tool","fingers","body"])
        palm, tool, fingers, body = scene["layers"]
        self.assertEqual(tool["path"][0][1:], anchor)
        self.assertEqual(tool["clip"], tool["path"])
        self.assertEqual(tool["fill"]["end"], [.4,.46])
        self.assertEqual(palm["path"][0][1:], anchor)
        self.assertEqual(fingers["path"][0][1:], anchor)
        self.assertEqual(body, raw["scene"]["layers"][3])

    def test_rejects_missing_duplicate_overlapping_or_invalid_pose(self):
        for key, value in (("parent_layers", ["palm","palm"]),
                           ("child_layers", ["missing"]), ("child_layers", ["palm"]),
                           ("pose", {"rotation_deg": False, "translation":[0,0]}),
                           ("pose", {"rotation_deg": 0, "translation":[3,3]})):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                apply({**request(), key:value})

    def test_authenticated_preview_preserves_fingers_over_handle(self):
        with tempfile.TemporaryDirectory() as tmp:
            token = "test-preview-token-12345"
            c = panel.create_app(tmp,token).test_client()
            endpoint = "/api/v1/graphics-attachment-preview"
            self.assertEqual(c.post(endpoint,json=request()).status_code,401)
            auth = {"Authorization":"Bearer "+token}
            self.assertEqual(c.post(endpoint,headers=auth,json={}).status_code,400)
            if not capabilities()["pathBackendAvailable"]:
                self.skipTest("optional Skia CPU backend unavailable")
            r = c.post(endpoint,headers=auth,json=request())
            self.assertEqual(r.status_code,200,r.get_json())
            j = r.get_json()
            self.assertEqual(j["attachment"]["anchor"],[.4,.4])
            self.assertEqual(j["attachment"]["request"],request())
            encoded = json.dumps(request(),sort_keys=True,separators=(",",":")).encode()
            self.assertEqual(j["attachment"]["request_sha256"],hashlib.sha256(encoded).hexdigest())
            replay = c.post(endpoint,headers=auth,json=j["attachment"]["request"]).get_json()
            self.assertEqual(replay["recipe_sha256"],j["recipe_sha256"])
            self.assertEqual(replay["image"]["sha256"],j["image"]["sha256"])
            self.assertFalse(j["art_approved"])
            raw = base64.b64decode(j["image"]["png_base64"])
            self.assertEqual(hashlib.sha256(raw).hexdigest(),j["image"]["sha256"])
            with Image.open(BytesIO(raw)) as im:
                self.assertEqual(im.getpixel((48,53)),(245,80,20,255))


if __name__ == "__main__":
    unittest.main()
