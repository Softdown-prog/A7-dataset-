"""Independent pixel-level audit of the ten V3 composition channels."""
import hashlib
from io import BytesIO

import numpy as np
from PIL import Image

RGBA = ("base", "base_relit", "effects", "effect_emissive", "composite",
        "visible_effect_emissive")
MASKS = ("effect_coverage", "composite_coverage", "occluder_coverage",
         "visible_effect_coverage")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(raw, receipt, key, size, mask=False):
    fmt, color, space = ("L8", 0, "linear") if mask else ("RGBA8", 6, "srgb")
    require(isinstance(raw, bytes) and len(raw) >= 33 and
            receipt.get("path") == key + ".png" and receipt.get("format") == fmt and
            receipt.get("color_space") == space and receipt.get("bytes") == len(raw) and
            receipt.get("sha256") == hashlib.sha256(raw).hexdigest(),
            "invalid composition receipt: " + key)
    require(raw[:16] == b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" and
            tuple(raw[24:26]) == (8, color) and
            int.from_bytes(raw[16:20], "big") == size and
            int.from_bytes(raw[20:24], "big") == size, "invalid PNG header: " + key)
    with Image.open(BytesIO(raw)) as im:
        require(im.format == "PNG" and im.mode == ("L" if mask else "RGBA") and
                im.size == (size, size), "invalid PNG: " + key)
        return np.array(im)


def audit(report, maps, base_manifest, native, base_raw):
    """Check output against independent source-over and native part ownership.

    Does not rerender geometry, effects or lighting. This is a consistency
    check, not a proof that the original render or artistic choices are right.
    """
    size = base_manifest["size"][0]
    require(type(size) is int and 32 <= size <= 512 and
            base_manifest["size"] == report["size"] == [size, size] and
            report["schema"] == "A7_GRAPHICS_EFFECT_COMPOSITION_PREVIEW_V3" and
            report["status"] == "review_required" and
            all(report.get(k) is False for k in
                ("art_approved", "training_approved", "runtime_promotion")),
            "invalid composition canvas or review status")
    keys = set(RGBA + MASKS)
    require(set(maps) == set(report["channels"]) == keys, "incomplete composition channels")
    require(maps["base"] == base_raw, "static base changed")
    a = {k: read(maps[k], report["channels"][k], k, size, k in MASKS) for k in keys}
    # Native maps use the same PNG encoding but categorical IDs are integer.
    part_receipt = base_manifest["channels"]["part_ids"]
    require(part_receipt.get("color_space") == "integer", "invalid part ID color space")
    ids = read(native["part_ids"], {**part_receipt, "color_space": "linear"},
               "part_ids", size, True)
    coverage = read(native["coverage"], base_manifest["channels"]["coverage"],
                    "coverage", size, True)
    require(np.array_equal(ids > 0, coverage > 0), "native ownership mismatch")
    require(np.array_equal(a["base"][..., 3], coverage) and
            np.array_equal(a["base_relit"][..., 3], coverage), "base alpha changed")
    fx = a["effects"]
    em = a["effect_emissive"]
    require(np.array_equal(fx[..., 3], a["effect_coverage"]) and
            np.array_equal(em[..., 3], a["effect_coverage"]), "effect alpha mismatch")
    occ = report["occlusion"]
    default, overrides = occ["default"], occ["part_placement"]
    require(default in ("front", "behind") and report["placement"] == default and
            isinstance(overrides, dict) and all(v in ("front", "behind") for v in overrides.values()) and
            occ["part_ids_sha256"] == part_receipt["sha256"] and
            occ["base_coverage_sha256"] == base_manifest["channels"]["coverage"]["sha256"],
            "occlusion receipt mismatch")
    lookup = np.full(256, default == "behind", dtype=bool)
    known = {0}
    names = set()
    for part in base_manifest["parts"]:
        code, name = part["code"], part["id"]
        require(type(code) is int and 1 <= code <= 128 and code not in known and
                isinstance(name, str) and name not in names, "invalid part legend")
        known.add(code)
        names.add(name)
        lookup[code] = overrides.get(name, default) == "behind"
    require(set(overrides) <= names and set(np.unique(ids)) <= known, "unknown part")
    behind = lookup[ids]
    expected_occ = np.where(behind, coverage, 0).astype(np.uint8)
    require(np.array_equal(a["occluder_coverage"], expected_occ), "occluder mismatch")
    visible = ((fx[..., 3].astype(np.uint32) * (255 - expected_occ.astype(np.uint32)) + 127) // 255).astype(np.uint8)
    require(np.array_equal(a["visible_effect_coverage"], visible), "visible coverage mismatch")
    visible_em = a["visible_effect_emissive"]
    require(np.array_equal(visible_em[..., 3], visible) and
            np.array_equal(visible_em[visible > 0, :3], em[visible > 0, :3]) and
            not np.any(visible_em[visible == 0, :3]), "visible emission mismatch")
    if not report["emission"]["light_proxies"]:
        require(maps["base_relit"] == base_raw and
                report["emission"]["relit_lighting_sha256"] is None, "unexpected relighting")
    else:
        require(isinstance(report["emission"]["relit_lighting_sha256"], str) and
                len(report["emission"]["relit_lighting_sha256"]) == 64, "missing relighting receipt")
    # Select source-over order using the original RGBA bytes, even at alpha zero.
    with Image.fromarray(a["base_relit"]) as b, Image.fromarray(fx) as f:
        with Image.alpha_composite(b, f) as front, Image.alpha_composite(f, b) as back:
            expected = np.where(behind[..., None], np.array(back), np.array(front))
    require(np.array_equal(a["composite"], expected) and
            np.array_equal(a["composite_coverage"], expected[..., 3]), "composite mismatch")
    return {"channels_checked": len(keys), "pixels_checked": size * size,
            "occluded_effect_pixels": int(np.count_nonzero((fx[..., 3] > 0) & (expected_occ > 0))),
            "visible_effect_pixels": int(np.count_nonzero(visible)),
            "relighting_pixels_verified": False}
