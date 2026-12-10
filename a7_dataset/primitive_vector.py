"""Bounded numerical primitive pilot, independent of the lossless token codec.

The conditional decoder supplies only fields explicitly requested in the input.
All other parameters are predictions. No reference recipe or seed is consulted.
"""
import math

import numpy as np

from .commands import encode, decode
from .geometry import EXTENDED_SPLITS
from .materials import MATERIALS
from .supervised import condition

SCHEMA = "A7_PRIMITIVE_VECTOR_V1"
# Frozen, authored ranges, not fitted to any split. Full primitive contract
# bounds except light elevation restricted to the upper hemisphere.
FIELDS = ("rx", "ry", "depth", "angle", "light_azimuth", "light_elevation",
          "ambient", "specular", "phase", "frequency", "strength")
BOUNDS = ((.025, .85), (.025, .85), (.025, .85), (-math.pi, math.pi),
          (-math.pi, math.pi), (0., math.pi/2), (0., 1.), (0., 1.),
          (0., 2*math.pi), (5., 9.), (.13, .24))

def validate_attributes(attrs):
    required = {"kind", "category", "canvas", "aspect", "relief", "color"}
    if (not isinstance(attrs, dict) or set(attrs) not in (required, required | {"material"})
            or attrs["kind"] != "primitive" or attrs["category"] not in EXTENDED_SPLITS
            or type(attrs["canvas"]) is not int or not 32 <= attrs["canvas"] <= 256
            or attrs["aspect"] not in ("wide", "tall", "balanced")
            or attrs["relief"] not in ("low", "medium", "high")
            or not isinstance(attrs["color"], list) or len(attrs["color"]) != 3
            or any(type(c) not in (int, float) or not math.isfinite(c) or not 0 <= c <= 255 for c in attrs["color"])
            or ("material" in attrs and attrs["material"] not in MATERIALS)):
        raise ValueError("unsupported primitive condition")

def active_mask(attrs):
    validate_attributes(attrs)
    return [True]*8 + ["material" in attrs]*3

def normalize(recipe):
    # Validate the original contract and geometry before using it as a target.
    decode(encode(recipe))
    attrs = condition(recipe)["attributes"]
    validate_attributes(attrs)
    x, y, z = recipe["light"]
    values = [recipe[k] for k in FIELDS[:4]]
    values += [math.atan2(y, x), math.atan2(z, math.hypot(x, y)),
               recipe["ambient"], recipe["specular"]]
    mask = active_mask(attrs)
    if "material" in recipe:
        values += [recipe["material"][k] for k in FIELDS[8:]]
    else:
        values += [0.]*3
    result = []
    for val, (lo, hi), enabled in zip(values, BOUNDS, mask):
        if not enabled:
            result.append(0.)
        else:
            if not lo <= val <= hi:
                raise ValueError("target outside numerical bounds")
            result.append(2*(val-lo)/(hi-lo)-1)
    return {"values": result, "active_mask": mask}

def reconstruct(attrs, normalized):
    """Strict bounded decoder; invalid predictions are errors, not repaired."""
    mask = active_mask(attrs)
    if not isinstance(normalized, (list, tuple, np.ndarray)) or len(normalized) != len(FIELDS):
        raise ValueError("invalid prediction shape")
    values = []
    for item, (lo, hi), enabled in zip(normalized, BOUNDS, mask):
        if isinstance(item, (bool, np.bool_)) or not isinstance(item, (int, float, np.integer, np.floating)):
            raise ValueError("invalid numeric prediction")
        val = float(item)
        if not math.isfinite(val) or not -1 <= val <= 1 or (not enabled and val != 0):
            raise ValueError("prediction outside normalized bounds or inactive field")
        values.append(lo + (val+1)*(hi-lo)/2 if enabled else 0.)
    rx, ry, depth, angle, az, elevation, ambient, specular, phase, frequency, strength = values
    if elevation <= 0:
        raise ValueError("light must face visible hemisphere")
    recipe = {"formula": attrs["category"], "size": attrs["canvas"],
              "rx": rx, "ry": ry, "depth": depth, "angle": angle,
              "color": list(attrs["color"]),
              "light": [math.cos(az)*math.cos(elevation), math.sin(az)*math.cos(elevation), math.sin(elevation)],
              "ambient": ambient, "specular": specular}
    if "material" in attrs:
        recipe["material"] = {"version": 1, "name": attrs["material"],
                              "phase": phase, "frequency": frequency, "strength": strength}
    # Only the permitted surface command is emitted; no arbitrary code or
    # free-form command stream. Existing geometry validation remains mandatory.
    recipe = decode(encode(recipe))
    if condition(recipe)["attributes"] != attrs:
        raise ValueError("prediction violates requested aspect or relief")
    return recipe

def normalized_batch(records):
    """Small collator for model targets; masking is explicit."""
    if not records:
        raise ValueError("empty vector batch")
    values, masks = [], []
    for attrs, target in records:
        mask = active_mask(attrs)
        if target["active_mask"] != mask:
            raise ValueError("incorrect active mask")
        reconstruct(attrs, target["values"])
        values.append(target["values"])
        masks.append(mask)
    return {"values": np.asarray(values, dtype=np.float32),
            "active_mask": np.asarray(masks, dtype=bool)}
