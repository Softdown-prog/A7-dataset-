"""Shared feature contract for training and CPU-only inference."""
import numpy as np

from .geometry import EXTENDED_SPLITS
from .materials import MATERIALS
from .primitive_vector import FIELDS, validate_attributes

SCHEMA = "A7_PRIMITIVE_MLP_V1"
CATEGORIES = tuple(EXTENDED_SPLITS)
MATERIAL_NAMES = ("none", *MATERIALS)
ASPECTS = ("wide", "balanced", "tall")
RELIEFS = ("low", "medium", "high")
WIDTH = len(CATEGORIES) + len(MATERIAL_NAMES) + len(ASPECTS) + len(RELIEFS) + 4
HIDDEN = 64

def architecture():
    return {"input": WIDTH, "hidden": [HIDDEN, HIDDEN], "output": len(FIELDS)}

def feature_order():
    return {"categories": list(CATEGORIES), "materials": list(MATERIAL_NAMES),
            "aspects": list(ASPECTS), "reliefs": list(RELIEFS),
            "numeric": ["canvas", "red", "green", "blue"]}

def features(attrs):
    validate_attributes(attrs)
    return np.asarray(
        [float(attrs["category"] == c) for c in CATEGORIES]
        + [float(attrs.get("material", "none") == m) for m in MATERIAL_NAMES]
        + [float(attrs["aspect"] == a) for a in ASPECTS]
        + [float(attrs["relief"] == r) for r in RELIEFS]
        + [(attrs["canvas"] - 32) / 224]
        + [c / 255 for c in attrs["color"]], dtype=np.float32)

def support_key(attrs):
    return attrs["category"], attrs.get("material", "none")
