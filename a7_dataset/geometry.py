"""Analytic height fields in a normalized, orthographic canvas."""
import numpy as np

SPLITS = {
    "ellipsoid": "train", "capsule": "train", "bevel": "train",
    "cone": "validation", "ring": "test",
}

def surface(recipe):
    n = recipe["size"]
    axis = (np.arange(n, dtype=np.float64) + .5) * 2 / n - 1
    x, y = np.meshgrid(axis, axis)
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
    else:
        raise ValueError("unknown formula")
    return h * recipe["depth"], q <= 1
