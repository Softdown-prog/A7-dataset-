import base64
import hashlib
from itertools import product
from io import BytesIO
import unittest

from PIL import Image

from a7_dataset.foundation_composition import preview
from a7_dataset.staff_composer import CROWNS, GEMS, WOOD, compose_staff


class StaffComposerTests(unittest.TestCase):
    def test_supported_combinations_replay(self):
        recipes, renders = set(), set()
        for wood, crown, gem in product(WOOD, CROWNS, GEMS):
            with self.subTest(wood=wood, crown=crown, gem=gem):
                r = compose_staff(f"Crie um cajado de madeira {wood} com coroa em {crown} e cristal {gem}.")
                p = preview(r)
                raw = base64.b64decode(p["image"]["png_base64"], validate=True)
                self.assertEqual(hashlib.sha256(raw).hexdigest(), p["image"]["sha256"])
                self.assertEqual(raw, base64.b64decode(preview(r)["image"]["png_base64"]))
                with Image.open(BytesIO(raw)) as im:
                    self.assertEqual((im.mode, im.size), ("RGBA", (96,96)))
                    self.assertEqual(im.getpixel((0,0))[3], 0)
                    self.assertGreater(im.getpixel((48,23))[3], 0)
                self.assertFalse(p["training_approved"])
                self.assertFalse(p["runtime_promotion"])
                recipes.add(p["recipe_sha256"])
                renders.add(p["image"]["sha256"])
        self.assertEqual((len(recipes),len(renders)), (18,18))

    def test_rejects_incomplete_unsupported_or_ambiguous(self):
        for brief in ("cajado de madeira escura",
                      "cajado de madeira escura coroa meia-lua anel cristal azul",
                      "cajado de madeira escura coroa em anel cristal verde quebrado",
                      "escudo de madeira escura coroa em anel cristal verde"):
            with self.subTest(brief=brief), self.assertRaises(ValueError):
                compose_staff(brief)

    def test_moon_has_transparent_space_next_to_visible_crystal(self):
        recipe = compose_staff("Cajado de madeira escura com coroa em meia-lua e cristal azul")
        p = preview(recipe)
        with Image.open(BytesIO(base64.b64decode(p["image"]["png_base64"]))) as im:
            self.assertEqual(im.getpixel((38,25))[3],0)
            self.assertGreater(im.getpixel((48,23))[3],0)
            self.assertGreater(im.getpixel((48,42))[3],0)
