import base64
import copy
import hashlib
import importlib.util
from io import BytesIO
import unittest

from PIL import Image
from a7_dataset.graphics_core import validate, preview, capabilities
from a7_dataset.graphics_core.examples import shield


class GraphicsCoreTests(unittest.TestCase):
    def test_example_contract(self):
        self.assertEqual(validate(shield())["size"], 512)

    def test_rejects_duplicate_and_unclosed_fill(self):
        scene = shield()
        scene["layers"].append(copy.deepcopy(scene["layers"][0]))
        with self.assertRaises(ValueError):
            validate(scene)
        scene = shield()
        scene["layers"][0]["path"].pop()
        with self.assertRaises(ValueError):
            validate(scene)

    def test_rejects_nonfinite_and_gradient(self):
        scene = shield()
        scene["layers"][0]["opacity"] = float("nan")
        with self.assertRaises(ValueError):
            validate(scene)
        scene = shield()
        scene["layers"][0]["fill"]["stops"][1]["at"] = 0
        with self.assertRaises(ValueError):
            validate(scene)

    def test_rejects_budget(self):
        scene = shield()
        scene["size"] = 1024
        scene["layers"] = [dict(scene["layers"][0], id=str(i)) for i in range(65)]
        with self.assertRaises(ValueError):
            validate(scene)

    def test_preview_cpu_when_available(self):
        if not capabilities()["pathBackendAvailable"]:
            self.skipTest("optional Skia CPU backend unavailable")
        scene = shield()
        scene["size"] = 128
        first, second = preview(scene), preview(scene)
        raw = base64.b64decode(first["image"]["png_base64"])
        self.assertEqual(first["image"]["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(first["image"]["sha256"], second["image"]["sha256"])
        self.assertFalse(first["art_approved"])
        self.assertFalse(first["training_approved"])
        with Image.open(BytesIO(raw)) as image:
            self.assertEqual(image.mode, "RGBA")
            self.assertEqual(image.size, (128,128))
            self.assertEqual(image.getpixel((0,0))[3], 0)
            self.assertGreater(image.getpixel((64,64))[3], 0)

    def test_panel_routes(self):
        from a7_dataset.panel import route
        self.assertEqual(route(None, "GET", "/api/v1/graphics-example"), shield())
        self.assertEqual(route(None, "GET", "/api/v1/capabilities")["graphics_core"]["schema"],
                         "A7_GRAPHICS_SCENE_V1")
        with self.assertRaises(ValueError):
            route(None, "POST", "/api/v1/graphics-preview", {})
