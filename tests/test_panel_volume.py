"""Panel volume preview uses real CPU renders and preserves API isolation."""
import base64
import copy
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from PIL import Image

from a7_dataset.batch import digest
from a7_dataset.panel import create_app
from a7_dataset.panel_volume import animation_preview, capabilities


def fixture():
    recipe = {
        "contract": "A7_VOLUMETRIC_V1",
        "materials": {"red": [210, 60, 50], "blue": [50, 90, 220]},
        "camera": {"elevation": 35, "span": 5, "target": [0, 0, 1]},
        "parts": [
            {"id": "base", "kind": "box", "material": "red",
             "center": [0, 0, .25], "radii": [.5, .3, .25]},
            {"id": "arm", "kind": "box", "material": "blue",
             "center": [.75, 0, 1], "radii": [.6, .18, .18]},
        ],
        "rig": {
            "contract": "A7_VOLUME_RIG_V1",
            "joints": [
                {"name": "root", "pivot": [0, 0, 0], "parent": None},
                {"name": "shoulder", "pivot": [0, 0, 1], "parent": "root"},
            ],
            "bindings": {"base": "root", "arm": "shoulder"},
        },
    }
    clip = {
        "contract": "A7_VOLUME_CLIP_V1", "id": "walk", "loop": True,
        "frameCount": 4, "frameDurationMs": 120, "groundParts": ["base"],
        "keyframes": [
            {"time": 0, "rotations": {}},
            {"time": .5, "rotations": {"shoulder": [0, 0, 90]}},
            {"time": 1, "rotations": {}},
        ],
    }
    return recipe, clip



def raw(payload):
    data = base64.b64decode(payload["base64"], validate=True)
    if len(data) != payload["bytes"] or digest(data) != payload["sha256"]:
        raise AssertionError("artifact integrity mismatch")
    return data


class PanelVolumeTests(unittest.TestCase):
    def test_real_preview_archive_and_masks(self):
        recipe, clip = fixture()
        spec = {"contract": "A7_VOLUME_MASK_SPEC_V1",
                "slots": {"body": ["base"], "equipment": ["arm"]}}
        request = {"recipe": recipe, "clip": clip, "size": 48, "mask_spec": spec}
        original = copy.deepcopy(request)
        result = animation_preview(request)
        self.assertEqual(request, original)
        self.assertEqual(result["contract"], capabilities()["contract"])
        self.assertEqual(result["status"], "review_required")
        for field in ("art_approved", "training_approved", "runtime_promotion"):
            self.assertFalse(result[field])
        manifest = result["manifest"]
        self.assertEqual(manifest["frameCount"], 4)
        self.assertEqual(manifest["rowOrder"], ["south", "east", "north", "west"])
        with Image.open(BytesIO(raw(result["spritesheet"]))) as atlas:
            self.assertEqual((atlas.mode, atlas.size), ("RGBA", (192, 192)))
        with Image.open(BytesIO(raw(result["overview"]))) as gif:
            self.assertEqual(gif.format, "GIF")
        with ZipFile(BytesIO(raw(result["bundle"]))) as bundle:
            self.assertIsNone(bundle.testzip())
            self.assertEqual(json.loads(bundle.read("preview/animation.json")), manifest)
            self.assertEqual(bundle.read("preview/spritesheet.png"), raw(result["spritesheet"]))
            self.assertEqual(bundle.read("preview/overview.gif"), raw(result["overview"]))
            for name, value in (("recipe.json", recipe), ("clip.json", clip), ("mask_spec.json", spec)):
                source = bundle.read("inputs/" + name)
                self.assertEqual(json.loads(source), value)
                self.assertEqual(digest(source), result["input_sha256"][name])
            self.assertEqual(json.loads(bundle.read("inputs/request.json")), {"size": 48})
            for direction, entries in manifest["masks"]["directions"].items():
                for index, entry in enumerate(entries):
                    self.assertEqual(entry["beauty"], manifest["directions"][direction][index])
                    with Image.open(BytesIO(bundle.read("preview/" + entry["beauty"]))) as beauty:
                        alpha = list(beauty.getchannel("A").getdata())
                    arrays = []
                    for path in entry["slots"].values():
                        with Image.open(BytesIO(bundle.read("preview/" + path))) as mask:
                            arrays.append(list(mask.getdata()))
                    self.assertEqual([sum(values) for values in zip(*arrays)], alpha)

    def test_authenticated_route_without_library_writes(self):
        recipe, clip = fixture()
        request = {"recipe": recipe, "clip": clip, "size": 32}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "library"
            token = "local-test-token-volume-12345"
            client = create_app(root, token).test_client()
            headers = {"Authorization": "Bearer " + token}
            url = "/api/v1/volume-animation-preview"
            self.assertEqual(client.post(url, json=request).status_code, 401)
            self.assertEqual(client.post(url, json=request, headers={
                **headers, "Origin": "https://untrusted.example"}).status_code, 403)
            response = client.post(url, json=request, headers=headers)
            self.assertEqual(response.status_code, 200)
            self.assertNotIn("masks", response.json["manifest"])
            self.assertEqual(client.get("/api/v1/capabilities", headers=headers).json[
                "volume_animation"], capabilities())
            self.assertFalse(root.exists())

    def test_rejects_invalid_inputs_and_arbitrary_paths(self):
        recipe, clip = fixture()
        request = {"recipe": recipe, "clip": clip, "size": 32}
        invalid = [dict(request, size=True), dict(request, size=1025),
                   dict(request, output="/tmp/elsewhere"), dict(request, mask_spec=None),
                   dict(request, clip=dict(clip, id="../escape")),
                   dict(request, recipe={k: v for k, v in recipe.items() if k != "rig"}),
                   dict(request, mask_spec={"contract": "A7_VOLUME_MASK_SPEC_V1",
                                           "slots": {"incomplete": ["base"]}})]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "library"
            token = "local-test-token-volume-12345"
            client = create_app(root, token).test_client()
            for value in invalid:
                with self.subTest(value=value):
                    response = client.post("/api/v1/volume-animation-preview", json=value,
                                           headers={"Authorization": "Bearer " + token})
                    self.assertEqual(response.status_code, 400)
            self.assertFalse(root.exists())


if __name__ == "__main__":
    unittest.main()
