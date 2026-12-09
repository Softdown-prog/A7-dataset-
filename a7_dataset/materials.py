"""Deterministic original surface appearance formulas, version 1.

These are stylized 2D albedo and highlight approximations, not a PBR renderer.
Geometry, depth and normal supervision intentionally remain unchanged.
"""
import math
import random

import numpy as np

MATERIALS = {
    "wood": ((142, 93, 49), .27, .09, 18),
    "metal": ((142, 157, 176), .24, .48, 48),
    "stone": ((130, 133, 126), .32, .04, 12),
    "leather": ((109, 67, 43), .29, .16, 22),
    "fabric": ((70, 106, 150), .38, .035, 10),
}

def apply_material(recipe, name, seed):
    color, ambient, specular, _ = MATERIALS[name]
    rng = random.Random(seed)
    tint = rng.uniform(.82, 1.18)
    return {
        **recipe,
        "color": [round(min(255, c * tint)) for c in color],
        "ambient": ambient,
        "specular": specular,
        "material": {"version": 1, "name": name,
                     "phase": rng.uniform(0, 2 * math.pi),
                     "frequency": rng.uniform(5, 9),
                     "strength": rng.uniform(.13, .24)},
    }

def validate_material(recipe):
    m = recipe["material"]
    if (not isinstance(m, dict) or set(m) != {"version", "name", "phase", "frequency", "strength"}
            or type(m["version"]) is not int or m["version"] != 1
            or m["name"] not in MATERIALS):
        raise ValueError("unknown material recipe")
    for key, lo, hi in (("phase", 0, 2 * math.pi), ("frequency", 5, 9), ("strength", .13, .24)):
        value = m[key]
        if type(value) not in (int, float) or not math.isfinite(value) or not lo <= value <= hi:
            raise ValueError("invalid material parameter: " + key)
    return m

def appearance(recipe):
    """Return RGB albedo field and scalar specular exponent."""
    m = validate_material(recipe)
    n = recipe["size"]
    axis = (np.arange(n, dtype=np.float64) + .5) * 2 / n - 1
    x, y = np.meshgrid(axis, axis)
    if "center" in recipe:
        x, y = x - recipe["center"][0], y - recipe["center"][1]
    a = recipe["angle"]
    u = (x * np.cos(a) + y * np.sin(a)) / recipe["rx"]
    v = (-x * np.sin(a) + y * np.cos(a)) / recipe["ry"]
    phase, f, strength = m["phase"], m["frequency"], m["strength"]
    # Band-limited, deterministic analytic detail in local coordinates.
    grain = (np.sin(f * 2 * u + phase) * np.cos(f * 1.7 * v - phase)
             + .5 * np.sin(f * 3.1 * u + f * 2.2 * v + phase)) / 1.5
    name = m["name"]
    if name == "wood":
        pattern = .75 * np.sin(f * 3 * u + 1.3 * np.sin(v * 3 + phase) + phase) + .25 * grain
    elif name == "metal":
        pattern = .65 * np.sin(f * 3.5 * u + phase) + .35 * np.sin(f * .7 * v + phase)
    elif name == "stone":
        vein = np.sin(f * .8 * u + f * .6 * v + 1.2 * grain + phase)
        pattern = .55 * grain + .45 * (1 - 2 * np.exp(-12 * vein ** 2))
    elif name == "leather":
        pattern = .6 * grain + .4 * np.sin(f * 2.3 * u + phase) * np.sin(f * 2.7 * v - phase)
    else:
        warp = np.sin(f * 3 * u + phase)
        weft = np.sin(f * 3 * v - phase)
        pattern = .65 * warp * weft + .35 * (warp + weft) / 2
    albedo = np.clip(np.asarray(recipe["color"], dtype=np.float64) * (1 + strength * pattern[..., None]), 0, 255)
    return albedo, MATERIALS[name][3]
