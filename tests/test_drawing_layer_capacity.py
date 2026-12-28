"""Boundary, persistence and transport regressions for large Drawing Lab scenes."""
import base64
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from a7_dataset import drawing_lab as dl, drawing_sessions as ds, drawing_worker as dw, panel


def layer(i):
    return {"id": f"detail-{i:05d}", "kind": "rect", "fill": "#c07840",
            "opacity": 1, "visible": True, "box": [i % 100, i // 100, 1, 1]}


def scene(count):
    return {"schema": dl.SCHEMA, "width": 128, "height": 128,
            "layers": [layer(i) for i in range(count)]}


class DrawingLayerCapacityTests(unittest.TestCase):
    def test_native_preview_at_ceiling_and_reject_above(self):
        self.assertEqual(dl.MAX_LAYERS, 10_000)
        s = scene(10_000)
        one = dl.preview({"scene": s})
        two = dl.preview({"scene": s})
        self.assertEqual(one["scene_sha256"], two["scene_sha256"])
        self.assertEqual(one["image"], two["image"])
        self.assertEqual(one["typescript"].count("ctx.fill();"), 10_000)
        image = Image.open(io.BytesIO(base64.b64decode(one["image"]["png_base64"])))
        self.assertEqual(image.mode, "RGBA")
        self.assertEqual(image.getpixel((48, 48)), (192, 120, 64, 255))
        self.assertEqual(image.getpixel((127, 127))[3], 0)
        self.assertFalse(one["art_approved"])
        s["layers"].append(layer(10_000))
        with self.assertRaisesRegex(ValueError, "invalid layers"):
            dl.validate(s)

    def test_detailed_scene_at_ceiling(self):
        # Real visible shapes; shared clip, gradient and stroke exercise the CPU renderer.
        root = {"id": "base", "kind": "rect", "box": [0, 0, 512, 512],
                "fill": "#85462d", "opacity": 1, "visible": True}
        layers = [root]
        for i in range(9_999):
            x, y = (i % 100) * 5, (i // 100) * 5
            layers.append({"id": f"scale-{i}", "kind": "polygon",
                "points": [[x,y+2],[x+2,y],[x+5,y+2],[x+3,y+5]],
                "fill": "#a36a3a", "visible": True, "opacity": .9,
                "clips": [{"id": "base", "mode": "intersect"}],
                "gradient": {"start": [x,y], "end": [x,y+5], "stops": [
                    {"offset": 0, "color": "#e3b16c"}, {"offset": 1, "color": "#653525"}]},
                "stroke": {"color": "#573123", "width": .5}})
        s = {"schema": dl.SCHEMA, "width": 512, "height": 512, "layers": layers}
        self.assertGreater(len(json.dumps({"scene": s})), panel.MAX_REQUEST)
        result = dl.preview({"scene": s})
        self.assertEqual(result["typescript"].count("createLinearGradient"), 9_999)
        image = Image.open(io.BytesIO(base64.b64decode(result["image"]["png_base64"])))
        self.assertEqual(image.size, (512,512))
        self.assertNotEqual(image.getpixel((2, 2)), image.getpixel((511, 511)))
        self.assertFalse(result["training_approved"])

    def test_persistent_worker_boundary_and_atomic_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ds.write(root, {"id": "large", "expected_revision": 0, "scene": scene(9_999)})
            request = {"id": "addition", "kind": "apply_operations", "payload": {
                "id": "large", "expected_revision": 1,
                "operations": [{"op": "add", "layer": layer(9_999)}], "note": "teto"}}
            dw.enqueue(root, request)
            self.assertTrue(dw.serve(root, once=True))
            self.assertEqual(dw.status(root, "addition")["status"], "completed")
            snapshot = ds.read(root, "large")
            self.assertEqual(snapshot["revision"], 2)
            self.assertEqual(len(snapshot["scene"]["layers"]), 10_000)
            self.assertEqual(len(ds.read_version(root, "large", 1)["scene"]["layers"]), 9_999)
            with self.assertRaisesRegex(ValueError, "invalid layers"):
                ds.apply_operations(root, {"id": "large", "expected_revision": 2,
                    "operations": [{"op": "add", "layer": layer(10_000)}], "note": "overflow"})
            self.assertEqual(ds.read(root, "large"), snapshot)

    def test_request_budget_is_scoped(self):
        self.assertEqual(panel.request_budget("drawing-lab/preview"), 32 * 1024 * 1024)
        self.assertEqual(panel.request_budget("drawing-lab/sessions"), 32 * 1024 * 1024)
        self.assertEqual(panel.request_budget("drawing-lab/operations"), 1024 * 1024)
        self.assertEqual(panel.request_budget("preview"), 1024 * 1024)
        self.assertEqual(panel.request_budget("model-chat"), 2048)

    @unittest.skipUnless(importlib.util.find_spec("flask"), "optional Flask panel unavailable")
    def test_http_large_scene_roundtrip_and_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            token = "local-test-token-1234567890"
            client = panel.create_app(Path(tmp), token).test_client()
            headers = {"Authorization": "Bearer " + token}
            page = client.get("/drawing-lab")
            self.assertIn(b'data-max-layers="10000"', page.data)
            s = scene(10_000)
            body = json.dumps({"scene": s}).encode()
            self.assertGreater(len(body), panel.MAX_REQUEST)
            path = "/api/v1/drawing-lab/preview"
            response = client.post(path, headers=headers, data=body, content_type="application/json")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(len(response.json["scene"]["layers"]), 10_000)
            self.assertEqual(client.post("/api/v1/drawing-lab/sessions", headers=headers,
                json={"id":"large","expected_revision":0,"scene":s}).status_code, 200)
            self.assertEqual(len(client.get("/api/v1/drawing-lab/sessions/large",
                headers=headers).json["scene"]["layers"]), 10_000)
            self.assertEqual(client.post("/api/v1/preview", headers=headers,
                data=body, content_type="application/json").status_code, 413)
            s["layers"].append(layer(10_000))
            self.assertEqual(client.post(path, headers=headers, json={"scene":s}).status_code, 400)
            self.assertEqual(client.post(path, headers=headers, data=b" "*(panel.MAX_DRAWING_REQUEST+1),
                content_type="application/json").status_code, 413)
            self.assertEqual(client.post(path, data=body, content_type="application/json").status_code, 401)


if __name__ == "__main__":
    unittest.main()
