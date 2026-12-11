"""Animation export contract checks, with a real small CPU raster and original size regression."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from a7_dataset.volume_engine import volume_animation_preview as preview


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


class VolumeAnimationPreviewTests(unittest.TestCase):
    def test_real_four_direction_export_and_atlas(self):
        recipe, clip = fixture()
        original = copy.deepcopy((recipe, clip))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest, = preview.run(recipe, [clip], root, 32)
            folder = root / "walk"
            self.assertEqual(manifest["contract"], "A7_VOLUME_ANIMATION_PREVIEW_V1")
            self.assertEqual(manifest["rowOrder"], ["south", "east", "north", "west"])
            self.assertEqual(manifest["frameCount"], 4)
            self.assertEqual(manifest["frameDurationMs"], 120)
            self.assertFalse(manifest["artApproved"])
            self.assertFalse(manifest["runtimePromotion"])
            self.assertEqual(json.loads((folder / "animation.json").read_text()), manifest)
            with Image.open(folder / "spritesheet.png") as sheet:
                self.assertEqual((sheet.mode, sheet.size), ("RGBA", (128, 128)))
                for row, direction in enumerate(manifest["rowOrder"]):
                    files = manifest["directions"][direction]
                    self.assertEqual(len(files), 4)
                    frames = []
                    for index, filename in enumerate(files):
                        with Image.open(folder / filename) as frame:
                            self.assertEqual(frame.mode, "RGBA")
                            self.assertEqual(frame.size, (32, 32))
                            self.assertIsNotNone(frame.getbbox())
                            self.assertEqual(frame.getpixel((0, 0))[3], 0)
                            tile = sheet.crop((32*index, 32*row, 32*(index+1), 32*(row+1)))
                            self.assertEqual(tile.tobytes(), frame.tobytes())
                            frames.append(frame.tobytes())
                    self.assertNotEqual(frames[0], frames[2])
                self.assertNotEqual(sheet.crop((0, 0, 32, 32)).tobytes(),
                                    sheet.crop((0, 32, 32, 64)).tobytes())
            with Image.open(folder / "overview.gif") as gif:
                self.assertEqual(gif.size, (192, 192))
                self.assertEqual(gif.info["loop"], 0)
                self.assertEqual(gif.n_frames, 4)
                for index in range(gif.n_frames):
                    gif.seek(index)
                    self.assertEqual(gif.info["duration"], 120)
            with self.assertRaisesRegex(ValueError, "empty output"):
                preview.run(recipe, [clip], root, 32)
        self.assertEqual((recipe, clip), original)

    def test_animated_masks_match_every_frame_and_preserve_legacy_export(self):
        recipe, clip = fixture()
        recipe["lighting"] = {"shadows": True}
        spec = {"contract": "A7_VOLUME_MASK_SPEC_V1",
                "slots": {"body": ["base"], "sleeve": ["arm"]},
                "regions": {"lower": ["base"], "upper": ["arm"]},
                "equipmentSlots": {"fixed": ["base"], "item": ["arm"]}}
        original = copy.deepcopy((recipe, clip, spec))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            legacy, = preview.run(recipe, [clip], root / "legacy", 48)
            result, = preview.run(recipe, [clip], root / "masked", 48, mask_spec=spec)
            folder = root / "masked" / "walk"
            self.assertNotIn("masks", legacy)
            self.assertEqual({k: v for k, v in result.items() if k != "masks"}, legacy)
            self.assertEqual(json.loads((folder / "animation.json").read_text()), result)
            masks = result["masks"]
            self.assertEqual(masks["contract"], "A7_VOLUME_ANIMATION_MASKS_V1")
            self.assertEqual(masks["supersample"], 1)
            self.assertEqual([o["code"] for o in masks["objects"]], [1, 2])
            self.assertEqual(set(masks["groups"]), {"slots", "regions", "equipmentSlots", "materials"})
            for filename in ("spritesheet.png", "overview.gif"):
                self.assertEqual((folder / filename).read_bytes(),
                                 (root / "legacy" / "walk" / filename).read_bytes())
            for direction, entries in masks["directions"].items():
                self.assertEqual(len(entries), 4)
                moving_masks = []
                for index, entry in enumerate(entries):
                    with self.subTest(direction=direction, frame=index):
                        self.assertEqual(entry["frameIndex"], index)
                        self.assertEqual(entry["beauty"], result["directions"][direction][index])
                        with Image.open(folder / entry["beauty"]) as beauty, \
                                Image.open(folder / entry["partIds"]) as ids:
                            alpha = list(beauty.getchannel("A").getdata())
                            codes = [r + 256*g for r, g, _ in ids.getdata()]
                            self.assertEqual((ids.mode, ids.size), ("RGB", (48, 48)))
                            self.assertEqual([255 if c else 0 for c in codes], alpha)
                            for family, groups in masks["groups"].items():
                                arrays = []
                                for name, members in groups.items():
                                    with Image.open(folder / entry[family][name]) as mask:
                                        self.assertEqual((mask.mode, mask.size), ("L", (48, 48)))
                                        pixels = list(mask.getdata())
                                        selected = {o["code"] for o in masks["objects"]
                                                    if o["part"] in members}
                                        self.assertEqual(pixels, [255 if c in selected else 0
                                                                  for c in codes])
                                        arrays.append(pixels)
                                        if family == "equipmentSlots" and name == "item":
                                            moving_masks.append(mask.tobytes())
                                self.assertEqual([sum(v) for v in zip(*arrays)], alpha)
                self.assertNotEqual(moving_masks[0], moving_masks[2])
        self.assertEqual((recipe, clip, spec), original)

    def test_invalid_mask_spec_is_rejected_before_writing(self):
        recipe, clip = fixture()
        spec = {"contract": "A7_VOLUME_MASK_SPEC_V1", "slots": {"incomplete": ["base"]}}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "new"
            with self.assertRaisesRegex(ValueError, "exactly once"):
                preview.run(recipe, [clip], root, 32, mask_spec=spec)
            self.assertFalse(root.exists())

    def test_missing_rig_and_duplicate_clip_rejected_before_export(self):
        recipe, clip = fixture()
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "new"
            with self.assertRaisesRegex(ValueError, "explicit"):
                preview.run({k: v for k, v in recipe.items() if k != "rig"}, [clip], output, 32)
            with self.assertRaisesRegex(ValueError, "Duplicate animation ID"):
                preview.run(recipe, [clip, clip], output, 32)
            self.assertFalse(output.exists())

    def test_preview_preserves_native_1024_pixels_and_caps_gif(self):
        # Port of the upstream resolution regression; mocked raster only.
        def render(_, posed, direction, size, **kwargs):
            frame = Image.new("RGBA", (size, size))
            pixel = (posed, list(preview.DIRECTIONS).index(direction), 0, 255)
            middle = size // 2
            frame.paste(pixel, (middle, middle, middle + 4, middle + 4))
            return frame

        clip = {"id": "scale", "frameCount": 4, "frameDurationMs": 80, "loop": True}
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(preview, "validate_clip", lambda *_: None), \
                patch.object(preview, "settings", lambda *_: (None, None, None, None, None, False)), \
                patch.object(preview, "clip_frames", lambda *_: range(4)), \
                patch.object(preview, "render", render):
            folder = Path(directory)
            manifest = preview.export_clip({}, (), None, clip, folder, 1024)
            self.assertEqual(manifest["size"], 1024)
            self.assertFalse(manifest["artApproved"])
            with Image.open(folder / "spritesheet.png") as sheet:
                self.assertEqual(sheet.size, (4096, 4096))
                self.assertEqual(sheet.getpixel((3584, 2560)), (3, 2, 0, 255))
                self.assertEqual(sheet.getpixel((0, 0)), (0, 0, 0, 0))
            with Image.open(folder / "overview.gif") as review:
                self.assertEqual(review.size, (1536, 1536))
                self.assertEqual(review.n_frames, 4)
            with self.assertRaisesRegex(ValueError, "1024"):
                preview.export_clip({}, (), None, clip, folder, 1025)


if __name__ == "__main__":
    unittest.main()
