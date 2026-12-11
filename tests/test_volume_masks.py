"""Depth-resolved mask tests for the migrated volume engine."""
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from a7_dataset.volume_engine.volume_animation import clip_frames
from a7_dataset.volume_engine.volume_masks import validate_spec, view_masks, run
from a7_dataset.volume_engine.volume_rig_spec import compile_rig
from a7_dataset.volume_engine.volumetric import DIRECTIONS, mesh, render

ROOT = Path(__file__).resolve().parents[1] / "examples" / "volume_engine"


def simple():
    recipe = {"contract": "A7_VOLUMETRIC_V1",
              "materials": {"red": [255, 0, 0], "blue": [0, 0, 255]},
              "camera": {"elevation": 28, "span": 5, "target": [0, 0, 1]},
              "parts": [
                  {"id": "front", "kind": "box", "material": "red",
                   "center": [0, -.5, 1], "radii": [.3, .3, .3]},
                  {"id": "back", "kind": "box", "material": "blue",
                   "center": [0, .5, 1], "radii": [.3, .3, .3]}]}
    spec = {"contract": "A7_VOLUME_MASK_SPEC_V1",
            "slots": {"coat": ["front"], "body": ["back"]}}
    return recipe, spec


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class VolumeMasksTests(unittest.TestCase):
    def assert_partition(self, beauty, masks):
        alpha = list(beauty.getchannel("A").getdata())
        for family, entries in masks.items():
            with self.subTest(family=family):
                self.assertEqual([sum(values) for values in
                                  zip(*(m.getdata() for m in entries.values()))], alpha)

    def test_depth_and_exact_partition(self):
        recipe, spec = simple()
        triangles = mesh(recipe)
        for direction, expected in (("south", "coat"), ("north", "body")):
            with self.subTest(direction=direction):
                beauty, ids, masks = view_masks(recipe, triangles, spec, direction, 96)
                self.assertEqual(beauty.tobytes(), render(recipe, triangles, direction, 96).tobytes())
                self.assertEqual(masks["slots"][expected].getpixel((48, 48)), 255)
                other = "body" if expected == "coat" else "coat"
                self.assertEqual(masks["slots"][other].getpixel((48, 48)), 0)
                self.assertEqual(ids.getpixel((0, 0)), (0, 0, 0))
                self.assert_partition(beauty, masks)
        with self.assertRaisesRegex(ValueError, "native resolution"):
            render(recipe, triangles, "south", 96, supersample=2, return_part_ids=True)

    def test_invalid_partitions(self):
        for family in ("slots", "regions", "equipmentSlots"):
            for partition in (
                {"a": ["front"]}, {"a": ["front", "back"], "b": ["front"]},
                {"a": ["front", "unknown"]}, {"../escape": ["front", "back"]},
            ):
                with self.subTest(family=family, partition=partition):
                    recipe, spec = simple()
                    spec[family] = partition
                    with self.assertRaises(ValueError):
                        validate_spec(recipe, spec)

    def test_code_256_is_not_background(self):
        recipe, spec = simple()
        original = recipe["parts"][0]
        recipe["parts"] = [dict(original, id=f"p{i}", center=[0, 10, 1])
                           for i in range(255)]
        recipe["parts"].append(dict(original, id="visible"))
        spec["slots"] = {"hidden": [p["id"] for p in recipe["parts"][:-1]],
                         "visible": ["visible"]}
        beauty, ids, masks = view_masks(recipe, mesh(recipe), spec, "south", 48)
        self.assertEqual(ids.getpixel((24, 24)), (0, 1, 0))
        self.assertEqual(masks["slots"]["visible"].getpixel((24, 24)), 255)
        self.assert_partition(beauty, masks)

    def test_same_color_occlusion_and_asset_binding(self):
        recipe, spec = simple()
        recipe["assetId"] = "overlap"
        recipe["materials"]["blue"] = recipe["materials"]["red"][:]
        spec["assetId"] = "wrong"
        with self.assertRaises(ValueError):
            validate_spec(recipe, spec)
        spec["assetId"] = "overlap"
        spec["regions"] = {"front_region": ["front"], "back_region": ["back"]}
        spec["equipmentSlots"] = {"front_item": ["front"], "back_item": ["back"]}
        triangles = mesh(recipe)
        for direction, expected in (("south", "front"), ("north", "back")):
            with self.subTest(direction=direction):
                beauty, ids, masks = view_masks(recipe, triangles, spec, direction, 64)
                self.assertEqual(beauty.tobytes(), render(recipe, triangles, direction, 64).tobytes())
                self.assertEqual(masks["regions"][expected + "_region"].getpixel((32, 32)), 255)
                self.assertEqual(masks["equipmentSlots"][expected + "_item"].getpixel((32, 32)), 255)
                self.assert_partition(beauty, masks)

    def test_migrated_specs_cover_all_parts(self):
        for recipe_path, spec_path, count in (
            ("wizard/wizard_v03.rigged.recipe.json", "wizard/wizard_v03.masks.json", 72),
            ("abyssal_pirate/volumetric_abyssal_pirate_04.json",
             "abyssal_pirate/volumetric_abyssal_pirate_04.masks.json", 107),
        ):
            with self.subTest(recipe=recipe_path):
                recipe, spec = read(recipe_path), read(spec_path)
                self.assertEqual(len(recipe["parts"]), count)
                self.assertEqual(validate_spec(recipe, spec), spec)

    def test_static_export_preserves_mask_manifest(self):
        recipe, spec = simple()
        spec["equipmentSlots"] = {"garment": ["front"], "fixed": ["back"]}
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "masks"
            result = run(recipe, spec, output, 48)
            self.assertEqual(result["contract"], "A7_VOLUME_MASK_EXPORT_V1")
            self.assertEqual(set(result["directions"]), set(DIRECTIONS))
            self.assertFalse(result["artApproved"])
            self.assertFalse(result["runtimePromotion"])
            self.assertEqual(json.loads((output / "masks.json").read_text()), result)
            self.assertTrue((output / "model.obj").is_file())
            self.assertTrue((output / "model.mtl").is_file())
            for entry in result["directions"].values():
                masks = {}
                for family in result["groups"]:
                    masks[family] = {}
                    for name, path in entry[family].items():
                        with Image.open(output / path) as mask:
                            self.assertEqual(mask.mode, "L")
                            masks[family][name] = mask.copy()
                with Image.open(output / entry["beauty"]) as beauty:
                    self.assert_partition(beauty, masks)
            with self.assertRaisesRegex(ValueError, "empty output"):
                run(recipe, spec, output, 48)

    def test_posed_wizard_masks_follow_real_four_direction_geometry(self):
        recipe = read("wizard/wizard_v03.rigged.recipe.json")
        spec = read("wizard/wizard_v03.masks.json")
        clip = read("wizard/wizard_v03.walk.json")
        bind = mesh(recipe)
        rig = compile_rig(recipe["rig"], {name for name, _, _ in bind})
        frames = list(clip_frames(bind, rig, clip))
        self.assertEqual(len(frames), 8)
        visible_staff = False
        for direction in DIRECTIONS:
            with self.subTest(direction=direction):
                beauty, ids, masks = view_masks(recipe, frames[2], spec, direction, 96)
                self.assertEqual(beauty.tobytes(), render(recipe, frames[2], direction, 96).tobytes())
                self.assert_partition(beauty, masks)
                visible_staff |= masks["regions"]["staff"].getbbox() is not None
                codes = [r + 256*g for r, g, _ in ids.getdata()]
                self.assertTrue(all(bool(code) == bool(alpha) for code, alpha in
                                    zip(codes, beauty.getchannel("A").getdata(), strict=True)))
        self.assertTrue(visible_staff)


if __name__ == "__main__":
    unittest.main()
