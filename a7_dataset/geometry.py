"""Analytic height fields in a normalized, orthographic canvas."""
import numpy as np

SPLITS = {
    "ellipsoid": "train", "capsule": "train", "bevel": "train",
    "cone": "validation", "ring": "test",
}

# Keep the original profile's order and split assignments immutable.
EXTENDED_SPLITS = {
    **SPLITS, "diamond": "train", "hexagon": "train", "cross": "train",
    "scallop": "validation", "crescent": "test",
}
OBJECT_SPLITS = {"sword": "train", "shield": "train", "tree": "train",
                 "house": "train", "chest": "validation", "tower": "test"}
PROFILES = {"classic": SPLITS, "extended": EXTENDED_SPLITS, "objects": OBJECT_SPLITS, "objects-v2": OBJECT_SPLITS, "objects-diverse-v1": OBJECT_SPLITS}

def surface(recipe):
    n = recipe["size"]
    axis = (np.arange(n, dtype=np.float64) + .5) * 2 / n - 1
    x, y = np.meshgrid(axis, axis)
    if "center" in recipe:
        x, y = x - recipe["center"][0], y - recipe["center"][1]
    a = recipe["angle"]
    u = (x * np.cos(a) + y * np.sin(a)) / recipe["rx"]
    v = (-x * np.sin(a) + y * np.cos(a)) / recipe["ry"]
    family = recipe["formula"]
    if family == "ellipsoid":
        q = np.hypot(u, v)
        h = np.sqrt(np.maximum(0, 1 - q*q))
    elif family == "capsule":
        # Rounded rectangle along local Y with endcaps.
        q = np.hypot(u, np.maximum(np.abs(v) - .40, 0) / .60)
        h = np.sqrt(np.maximum(0, 1 - q*q))
    elif family == "bevel":
        q = np.maximum(np.abs(u), np.abs(v))
        h = np.clip((1 - q) / .28, 0, 1)
    elif family == "cone":
        q = np.hypot(u, v)
        h = np.maximum(0, 1 - q)
    elif family == "ring":
        q = np.abs(np.hypot(u, v) - .68) / .32
        h = np.sqrt(np.maximum(0, 1 - q*q))
    elif family == "diamond":
        q = np.abs(u) + np.abs(v)
        h = np.clip((1 - q) / .55, 0, 1)
    elif family == "hexagon":
        q = np.maximum(np.abs(v), .8660254037844386 * np.abs(u) + .5 * np.abs(v))
        # Rounded crown on a six-sided footprint.
        h = np.sqrt(np.maximum(0, 1 - q*q))
    elif family == "cross":
        vertical = np.maximum(np.abs(u) / .38, np.abs(v))
        horizontal = np.maximum(np.abs(u), np.abs(v) / .38)
        q = np.minimum(vertical, horizontal)
        h = np.clip((1 - q) / .45, 0, 1)
    elif family == "scallop":
        theta = np.arctan2(v, u)
        boundary = .84 + .15 * np.cos(5 * theta)
        q = np.hypot(u, v) / boundary
        h = np.sqrt(np.maximum(0, 1 - q*q))
    elif family == "crescent":
        outer = np.hypot(u, v)
        inner = np.hypot(u - .52, v)
        # Intersection of the outer disk and the exterior of an offset disk.
        clearance = np.minimum(1 - outer, inner - .79)
        mask = clearance >= 0
        h = np.clip(clearance / .36, 0, 1)
        return h * recipe["depth"], mask
    elif family in ("blade", "roof"):
        width = np.clip((v + 1) / (.65 if family == "blade" else 2), .04, 1)
        q = np.maximum(np.abs(v), np.abs(u) / width)
        h = np.clip((1 - q) / .65, 0, 1)
    else:
        raise ValueError("unknown formula")
    return h * recipe["depth"], q <= 1
