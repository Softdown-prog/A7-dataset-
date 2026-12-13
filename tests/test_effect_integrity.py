import base64
from copy import deepcopy
import hashlib
from io import BytesIO
import unittest

import numpy as np
from PIL import Image

from a7_dataset import drawing_effect_animation as temporal
from a7_dataset.graphics_core import effect_integrity as integrity


def encode(value):
    stream = BytesIO()
    Image.fromarray(value).save(stream, format="PNG", compress_level=6)
    return stream.getvalue()


def receipt(key, raw, space=None):
    mask = key.endswith("_coverage") or key in ("coverage", "part_ids")
    return {"path": key+".png", "format": "L8" if mask else "RGBA8",
            "color_space": space or ("linear" if mask else "srgb"),
            "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}


def fixture(fx, default="front"):
    n = fx.shape[0]
    base = np.zeros_like(fx)
    base[n//4:3*n//4, n//4:3*n//4] = [130, 80, 40, 255]
    base[n//4, n//4:3*n//4, 3] = 128
    ids = np.zeros((n, n), np.uint8)
    ids[n//4:3*n//4, n//4:n//2] = 1
    ids[n//4:3*n//4, n//2:3*n//4] = 2
    coverage = base[..., 3]
    native = {"coverage": encode(coverage), "part_ids": encode(ids)}
    bm = {"size": [n, n], "parts": [{"code": 1, "id": "body"}, {"code": 2, "id": "arm"}],
          "channels": {k: receipt(k, v, "integer" if k == "part_ids" else "linear")
                       for k, v in native.items()}}
    em = fx.copy()
    em[..., :3] = [220, 100, 30]
    behind = (ids == 1) if default == "front" else (ids != 2)
    occ = np.where(behind, coverage, 0).astype(np.uint8)
    vis = np.rint(fx[..., 3].astype(float)*(1-occ.astype(float)/255)).astype(np.uint8)
    vem = em.copy()
    vem[..., 3] = vis
    vem[vis == 0, :3] = 0
    front = np.array(Image.alpha_composite(Image.fromarray(base), Image.fromarray(fx)))
    back = np.array(Image.alpha_composite(Image.fromarray(fx), Image.fromarray(base)))
    composite = np.where(behind[..., None], back, front)
    arrays = dict(base=base, base_relit=base, effects=fx, effect_emissive=em,
                  composite=composite, visible_effect_emissive=vem,
                  effect_coverage=fx[..., 3], composite_coverage=composite[..., 3],
                  occluder_coverage=occ, visible_effect_coverage=vis)
    maps = {k: encode(v) for k, v in arrays.items()}
    report = {"schema": "A7_GRAPHICS_EFFECT_COMPOSITION_PREVIEW_V3", "size": [n, n],
              "status": "review_required", "art_approved": False, "training_approved": False,
              "runtime_promotion": False, "placement": default,
              "occlusion": {"default": default, "part_placement": {"body": "behind", "arm": "front"},
                            "part_ids_sha256": bm["channels"]["part_ids"]["sha256"],
                            "base_coverage_sha256": bm["channels"]["coverage"]["sha256"]},
              "emission": {"light_proxies": [], "relit_lighting_sha256": None},
              "channels": {k: receipt(k, raw) for k, raw in maps.items()}}
    return report, maps, bm, native, maps["base"]


class EffectIntegrityTests(unittest.TestCase):
    def test_real_effects_on_reference_base(self):
        for family in temporal.OPERATORS:
            clip = temporal.example(family)
            for i in (0, 3, 6, 9):
                frame = temporal.preview({"clip": clip, "frame": i})
                with Image.open(BytesIO(base64.b64decode(frame["image"]["png_base64"]))) as im:
                    pixels = np.array(im)
                for placement in ("front", "behind"):
                    with self.subTest(family=family, frame=i, placement=placement):
                        report = integrity.audit(*fixture(pixels, placement))
                        self.assertEqual(report["channels_checked"], 10)
                        self.assertFalse(report["relighting_pixels_verified"])

    def test_rehashed_corruption(self):
        for size in (32, 96, 256, 512):
            fx = np.full((size, size, 4), [20, 120, 230, 128], dtype=np.uint8)
            original = fixture(fx)
            integrity.audit(*original)
            for key in ("base_relit", "effects", "effect_emissive", "composite",
                        "visible_effect_emissive", *integrity.MASKS):
                with self.subTest(size=size, channel=key):
                    report, maps, bm, native, base = deepcopy(original)
                    with Image.open(BytesIO(maps[key])) as im:
                        pixels = np.array(im)
                    # Corrupt alpha for raw effect images, RGB for composite/emission.
                    if pixels.ndim == 3:
                        c = 3 if key in ("base_relit", "effects", "effect_emissive") else 0
                        pixels[0, 0, c] ^= 1
                    else:
                        pixels[0, 0] ^= 1
                    maps[key] = encode(pixels)
                    report["channels"][key] = receipt(key, maps[key])
                    with self.assertRaises(ValueError):
                        integrity.audit(report, maps, bm, native, base)

    def test_invalid_metadata(self):
        original = fixture(np.full((32, 32, 4), 128, dtype=np.uint8))
        for change in ("flags", "unknown_part", "hash", "missing_channel", "unexpected_lighting"):
            with self.subTest(change=change):
                report, maps, bm, native, base = deepcopy(original)
                if change == "flags":
                    report["art_approved"] = True
                elif change == "unknown_part":
                    report["occlusion"]["part_placement"]["absent"] = "front"
                elif change == "hash":
                    report["occlusion"]["part_ids_sha256"] = "0"*64
                elif change == "missing_channel":
                    maps.pop("effect_coverage")
                else:
                    report["emission"]["relit_lighting_sha256"] = "0"*64
                with self.assertRaises(ValueError):
                    integrity.audit(report, maps, bm, native, base)
