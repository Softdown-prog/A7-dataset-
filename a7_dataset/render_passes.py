"""Opt-in aligned render passes for the original analytic height-field engine.

Not camera depth, not a PBR renderer, and not a corpus export.
"""
import base64
from io import BytesIO
import platform

import numpy as np
import PIL
from PIL import Image

from . import __version__
from .batch import digest, json_bytes
from .commands import encode, decode
from .composition import assemble
from .maps import encode as png
from .materials import appearance
from .render import fields, render

SCHEMA = "A7_RENDER_PASSES_V1"
CHANNELS = {
    "beauty": ("RGBA8", "srgb"),
    "albedo": ("RGBA8", "srgb"),
    "normal": ("RGBA8", "linear"),
    "height": ("L16", "linear"),
    "emissive": ("RGBA8", "srgb"),
    "coverage": ("L8", "linear"),
    "part_ids": ("L8", "integer"),
    "material_ids": ("L8", "integer"),
    "camera_depth": ("L16", "linear"),
}


def capabilities():
    return {"schema": SCHEMA, "endpoint": "/api/v1/render-passes-preview",
            "backend": "analytic-height-v1", "sizeRange": [32, 256],
            "objectSizeRange": [64, 256], "channels": list(CHANNELS),
            "unavailable": ["camera_depth"], "persistent": False,
            "training": False, "emission": "non_emissive_legacy_only"}


def pigment(recipe):
    if "material" in recipe:
        rgb, _ = appearance(recipe)
    else:
        rgb = np.asarray(recipe["color"], dtype=np.float64)
    return np.rint(np.clip(rgb, 0, 255)).astype(np.uint8)


def _rgba(mask):
    value = np.zeros((*mask.shape, 4), dtype=np.uint8)
    value[..., 3] = mask.astype(np.uint8) * 255
    return value


def _arrays(recipe):
    if "parts" in recipe:
        height, mask, normals, labels, beauty = assemble(recipe, shaded=True)
        parts = recipe["parts"]
    else:
        height, mask, normals = fields(recipe)
        _, beauty = render(recipe)
        labels = mask.astype(np.uint8)
        parts = [{"id": "surface", "primitive": recipe}]
    albedo = _rgba(mask)
    material_ids = np.zeros(mask.shape, dtype=np.uint8)
    # Sorted material names make codes independent of part ordering.
    material_names = sorted({p["primitive"].get("material", {}).get("name", "unassigned")
                             for p in parts})
    material_codes = {name: i + 1 for i, name in enumerate(material_names)}
    part_legend = []
    for i, part in enumerate(parts, 1):
        p = part["primitive"]
        selected = labels == i
        rgb = pigment(p)
        albedo[selected, :3] = rgb if rgb.ndim == 1 else rgb[selected]
        name = p.get("material", {}).get("name", "unassigned")
        material_ids[selected] = material_codes[name]
        part_legend.append({"code": i, "id": part["id"], "material_code": material_codes[name]})
    height_map = np.zeros(mask.shape, dtype=np.uint16)
    height_map[mask] = np.rint(np.clip(height[mask] / recipe["depth"], 0, 1) * 65535).astype(np.uint16)
    normal_map = _rgba(mask)
    normal_map[mask, :3] = np.rint(np.clip((normals[mask] + 1) * 127.5, 0, 255)).astype(np.uint8)
    # Existing height recipes have no emission term at all. Black is exact here,
    # not an estimate of a missing channel. Alpha still describes coverage.
    emissive = _rgba(mask)
    arrays = {"beauty": beauty, "albedo": albedo, "normal": normal_map,
              "height": height_map, "emissive": emissive, "coverage": albedo[..., 3],
              "part_ids": labels, "material_ids": material_ids}
    return arrays, part_legend, [{"code": material_codes[n], "name": n} for n in material_names]


def build(recipe):
    """Return (manifest, PNG bytes by channel); no side effects.

    Validate through the existing drawing-command contract. All maps reuse
    the legacy painter's visible ownership, not an invented camera Z buffer.
    """
    if not isinstance(recipe, dict):
        raise ValueError("expected recipe object")
    recipe = decode(encode(recipe))
    arrays, parts, materials = _arrays(recipe)
    payloads = {key: png(value) for key, value in arrays.items()}
    with Image.fromarray(arrays["coverage"]) as coverage:
        bbox = coverage.getbbox()
    size = recipe["size"]
    manifest = {
        "schema": SCHEMA, "backend": "analytic-height-v1",
        "environment": {"generator": __version__, "python": platform.python_version(),
                        "numpy": np.__version__, "pillow": PIL.__version__},
        "recipe_sha256": digest(json_bytes(recipe)),
        "size": [size, size], "origin": "top_left", "pivot": None,
        "direction": "front", "frame": 0, "crop": [0, 0, size, size],
        "alpha_bbox": list(bbox) if bbox else None,
        "coverage": "binary_opaque", "ownership": "legacy_painter_order",
        "normal": {"space": "projected_canvas", "axes": ["right", "down", "toward_camera"],
                   "encoding": "(n+1)/2", "source": "analytic_height_gradient"},
        "height": {"range": [0, recipe["depth"]], "units": "normalized_canvas",
                   "encoding": "uint16_unorm", "meaning": "local_surface_height_not_camera_depth"},
        "emission": {"intensity_linear": 0, "source": "legacy_non_emissive"},
        "parts": parts, "materials": materials,
        "status": "review_required", "art_approved": False,
        "training_approved": False, "runtime_promotion": False,
        "channels": {},
    }
    for key, (fmt, color_space) in CHANNELS.items():
        entry = {"available": key in payloads, "format": fmt, "color_space": color_space}
        if key in payloads:
            raw = payloads[key]
            entry.update({"path": key + ".png", "bytes": len(raw), "sha256": digest(raw)})
        else:
            entry["reason"] = "no_camera_depth_in_legacy_height_field"
        manifest["channels"][key] = entry
    return manifest, payloads


def preview(data):
    if not isinstance(data, dict) or set(data) != {"recipe"}:
        raise ValueError("expected recipe object")
    manifest, payloads = build(data["recipe"])
    return {"manifest": manifest, "recipe": data["recipe"],
            "images": {k: {"png_base64": base64.b64encode(raw).decode("ascii")}
                       for k, raw in payloads.items()}}
