"""V2 structural variants and raster-verified contact landmarks.

The landmarks are supervised contact points, not physical joints or IK.
"""
import numpy as np

from .composition import object_recipe, TEMPLATES
from .geometry import surface

VARIANTS = ("standard", "alternate")

def variant_recipe(family, seed, size, variant):
    if variant not in VARIANTS:
        raise ValueError("unknown structural variant")
    recipe = object_recipe(family, seed, size)
    parts = recipe["parts"]
    by_id = {p["id"]: p["primitive"] for p in parts}
    if variant == "alternate":
        if family == "sword":
            by_id["guard"]["formula"] = "ellipsoid"
            by_id["pommel"]["formula"] = "diamond"
            by_id["blade"]["rx"] *= 1.15
        elif family == "shield":
            by_id["rim"]["formula"] = "ellipsoid"
            by_id["face"]["formula"] = "ellipsoid"
            by_id["boss"]["formula"] = "diamond"
        elif family == "tree":
            by_id["crown"]["formula"] = "ellipsoid"
            by_id["right"]["center"][1] += .10
            by_id["left"]["rx"] *= 1.12
        elif family == "house":
            # One-window layout instead of a symmetric pair.
            parts[:] = [p for p in parts if p["id"] != "window_right"]
            by_id["window_left"]["formula"] = "ellipsoid"
        elif family == "chest":
            by_id["lid"]["formula"] = "bevel"
            by_id["lock"]["formula"] = "ellipsoid"
        elif family == "tower":
            by_id["shaft"]["formula"] = "capsule"
            by_id["door"]["formula"] = "bevel"
            by_id["window"]["formula"] = "ellipsoid"
    recipe.update(version=2, variant=variant, sockets=[])
    # Find a stable contact landmark on the intersection of full part masks.
    # Choose maximum joint relief, with row-major tie-breaking.
    surfaces = {p["id"]: surface(p["primitive"]) for p in parts}
    for part in parts[1:]:
        parent, child = part["parent"], part["id"]
        ph, pm = surfaces[parent]
        ch, cm = surfaces[child]
        shared = pm & cm
        if not np.any(shared):
            raise ValueError("disconnected socket")
        score = np.where(shared, np.minimum(ph, ch), -1.)
        y, x = np.unravel_index(int(np.argmax(score)), score.shape)
        recipe["sockets"].append({"parent": parent, "child": child, "pixel": [int(x), int(y)]})
    return recipe

def validate_sockets(recipe):
    if recipe["variant"] not in VARIANTS:
        raise ValueError("invalid structural variant")
    parts = recipe["parts"]
    sockets = recipe["sockets"]
    expected = {(p["parent"], p["id"]) for p in parts[1:]}
    if not isinstance(sockets, list) or len(sockets) != len(expected):
        raise ValueError("incomplete sockets")
    seen = set()
    for socket in sockets:
        if not isinstance(socket, dict) or set(socket) != {"parent", "child", "pixel"}:
            raise ValueError("invalid socket")
        edge = (socket["parent"], socket["child"])
        pixel = socket["pixel"]
        if (edge not in expected or edge in seen or not isinstance(pixel, list)
                or len(pixel) != 2 or any(type(v) is not int or not 0 <= v < recipe["size"] for v in pixel)):
            raise ValueError("invalid socket edge or pixel")
        seen.add(edge)

def check_contacts(recipe, masks):
    for socket in recipe["sockets"]:
        x, y = socket["pixel"]
        if not (masks[socket["parent"]][y, x] and masks[socket["child"]][y, x]):
            raise ValueError("socket outside shared contact")
