"""Original 2D assembly recipes with explicit layer order and parent overlap."""
import math
import random

import numpy as np

from .geometry import EXTENDED_SPLITS, OBJECT_SPLITS, surface
from .materials import apply_material, validate_material

# name, parent, primitive, material, x, y, rx, ry, relief, optional tint
PANEL_STAFF_STUDY = "staff-study"  # Preview only; not in OBJECT_SPLITS.

TEMPLATES = {
    "sword": (
        ("blade", None, "blade", "metal", 0, -.27, .14, .51, .075, None),
        ("guard", "blade", "capsule", "metal", 0, .19, .31, .075, .06, (190, 145, 63)),
        ("grip", "guard", "bevel", "leather", 0, .38, .095, .23, .07, None),
        ("pommel", "grip", "ellipsoid", "metal", 0, .63, .13, .13, .095, (190, 145, 63)),
    ),
    "shield": (
        ("rim", None, "hexagon", "metal", 0, 0, .63, .73, .17, None),
        ("face", "rim", "hexagon", "wood", 0, 0, .51, .60, .13, None),
        ("boss", "face", "ellipsoid", "metal", 0, 0, .21, .22, .17, None),
    ),
    "tree": (
        ("trunk", None, "bevel", "wood", 0, .31, .135, .48, .10, None),
        ("crown", "trunk", "scallop", "fabric", 0, -.25, .49, .46, .32, (67, 131, 58)),
        ("left", "crown", "ellipsoid", "fabric", -.29, -.14, .32, .29, .23, (49, 104, 47)),
        ("right", "crown", "ellipsoid", "fabric", .28, -.30, .31, .32, .25, (86, 151, 65)),
    ),
    "house": (
        ("walls", None, "bevel", "stone", 0, .24, .59, .50, .16, None),
        ("roof", "walls", "roof", "wood", 0, -.39, .72, .43, .22, (154, 71, 47)),
        ("door", "walls", "bevel", "wood", 0, .46, .16, .26, .065, None),
        ("window_left", "walls", "bevel", "metal", -.35, .12, .115, .12, .045, (126, 171, 189)),
        ("window_right", "walls", "bevel", "metal", .35, .12, .115, .12, .045, (126, 171, 189)),
    ),
    "chest": (
        ("body", None, "bevel", "wood", 0, .21, .65, .36, .18, None),
        ("lid", "body", "capsule", "wood", 0, -.20, .65, .30, .22, None),
        ("lock", "body", "bevel", "metal", 0, .05, .13, .18, .06, (190, 145, 63)),
    ),
    "tower": (
        ("shaft", None, "bevel", "stone", 0, .16, .34, .62, .16, None),
        ("roof", "shaft", "roof", "wood", 0, -.55, .51, .35, .19, (114, 73, 91)),
        ("door", "shaft", "capsule", "wood", 0, .55, .13, .23, .065, None),
        ("window", "shaft", "capsule", "metal", 0, -.10, .10, .15, .045, (113, 159, 182)),
    ),
}

def object_recipe(family, seed, size):
    rng = random.Random(seed)
    sx, sy = rng.uniform(.85, 1.0), rng.uniform(.85, 1.0)
    ox, oy = rng.uniform(-.035, .035), rng.uniform(-.035, .035)
    az = rng.uniform(-2.8, -1.0)
    elevation = rng.uniform(.65, 1.0)
    light = [math.cos(az)*math.cos(elevation), math.sin(az)*math.cos(elevation), math.sin(elevation)]
    parts = []
    for name, parent, shape, material, x, y, rx, ry, relief, color in TEMPLATES[family]:
        p = apply_material({
            "formula": shape, "size": size, "center": [x*sx + ox, y*sy + oy],
            "rx": rx*sx, "ry": ry*sy, "depth": relief,
            "angle": 0., "light": light,
        }, material, rng.getrandbits(64))
        if color:
            tint = rng.uniform(.87, 1.12)
            p["color"] = [round(min(255, c*tint)) for c in color]
        parts.append({"id": name, "parent": parent, "primitive": p})
    return {"formula": family, "version": 1, "size": size,
            "depth": 1., "light": light, "parts": parts}

def number(value, low, high):
    return type(value) in (int, float) and math.isfinite(value) and low <= value <= high

def vector(value, n, low, high):
    return isinstance(value, list) and len(value) == n and all(number(v, low, high) for v in value)

def validate_object(recipe):
    version = recipe.get("version")
    keys = {"formula", "version", "size", "depth", "light", "parts"}
    if version == 2:
        keys |= {"variant", "sockets"}
    if (set(recipe) != keys
            or (recipe["formula"] not in OBJECT_SPLITS
                and not (recipe["formula"] == PANEL_STAFF_STUDY and version == 2))
            or type(recipe["version"]) is not int or recipe["version"] not in (1, 2)
            or type(recipe["size"]) is not int or not 64 <= recipe["size"] <= 256
            or recipe["depth"] != 1 or not vector(recipe["light"], 3, -1, 1)
            or abs(sum(v*v for v in recipe["light"]) - 1) > 1e-6
            or recipe["light"][2] <= 0):
        raise ValueError("invalid object contract")
    parts = recipe["parts"]
    if not isinstance(parts, list) or not 2 <= len(parts) <= 16:
        raise ValueError("invalid parts")
    seen = set()
    for i, part in enumerate(parts):
        if set(part) != {"id", "parent", "primitive"}:
            raise ValueError("invalid part")
        name, parent, p = part["id"], part["parent"], part["primitive"]
        if (not isinstance(name, str) or not 1 <= len(name) <= 32
                or name in seen or (parent is not None if i == 0 else parent not in seen)):
            raise ValueError("invalid hierarchy")
        seen.add(name)
        if (set(p) != {"formula", "size", "center", "rx", "ry", "depth", "angle",
                       "light", "color", "ambient", "specular", "material"}
                or p["formula"] not in (*EXTENDED_SPLITS, "blade", "roof")
                or p["size"] != recipe["size"] or p["light"] != recipe["light"]
                or not vector(p["center"], 2, -.9, .9)
                or not vector(p["color"], 3, 0, 255)
                or not all(number(p[k], .025, .85) for k in ("rx", "ry", "depth"))
                or not number(p["angle"], -math.pi, math.pi)
                or not number(p["ambient"], 0, 1) or not number(p["specular"], 0, 1)):
            raise ValueError("invalid part primitive")
        validate_material(p)
    if version == 2:
        from .structures import validate_sockets
        validate_sockets(recipe)
    return parts

def assemble(recipe, shaded=False):
    # Local import keeps primitive renderer independent of the composition module.
    from .render import fields, render
    parts = validate_object(recipe)
    n = recipe["size"]
    height = np.zeros((n, n), dtype=np.float64)
    normals = np.zeros((n, n, 3), dtype=np.float64)
    normals[..., 2] = 1
    labels = np.zeros((n, n), dtype=np.uint8)
    rgba = np.zeros((n, n, 4), dtype=np.uint8) if shaded else None
    masks = {}
    for i, part in enumerate(parts, 1):
        p = part["primitive"]
        h, mask, normal = fields(p)
        if (mask[[0, -1], :].any() or mask[:, [0, -1]].any()
                or (part["parent"] is not None and not np.any(mask & masks[part["parent"]]))):
            raise ValueError("clipped or disconnected part")
        masks[part["id"]] = mask
        height[mask] = h[mask]
        normals[mask] = normal[mask]
        labels[mask] = i
        if shaded:
            _, image = render(p)
            rgba[mask] = image[mask]
    if recipe["version"] == 2:
        from .structures import check_contacts
        check_contacts(recipe, masks)
    if any(not np.any(labels == i) for i in range(1, len(parts) + 1)):
        raise ValueError("fully occluded part")
    return height, labels > 0, normals, labels, rgba
