"""Rigid attachments for vector scenes; explicit layer sets and painter order."""
import copy
import hashlib
import json
import math

from . import scene as contract
from .render import preview

SCHEMA = "A7_GRAPHICS_ATTACHMENT_V1"


def _layer_set(values, available):
    contract.require(
        isinstance(values, list) and 1 <= len(values) <= contract.MAX_LAYERS
        and all(isinstance(v, str) and v in available for v in values),
        "attachment layer not found",
    )
    checked = set(values)
    contract.require(len(checked) == len(values), "duplicate attachment layer")
    contract.require(all(available[v]["kind"] == "path" for v in checked),
                     "attachment requires vector path layers")
    return checked


def apply(request):
    """Return transformed scene and the shared anchor; do not mutate the input."""
    contract.fields(request, ("schema", "scene", "parent_layers", "child_layers",
                              "socket", "plug", "pose"))
    contract.require(request["schema"] == SCHEMA, "invalid graphics attachment schema")
    scene = contract.validate(request["scene"])
    available = {layer["id"]: layer for layer in scene["layers"]}
    parent = _layer_set(request["parent_layers"], available)
    child = _layer_set(request["child_layers"], available)
    contract.require(not parent & child, "attachment layer sets overlap")
    sx, sy = contract.point(request["socket"])
    gx, gy = contract.point(request["plug"])
    pose = request["pose"]
    contract.fields(pose, ("rotation_deg", "translation"), ("pivot",))
    px, py = contract.point(pose.get("pivot", request["socket"]))
    tx, ty = contract.point(pose["translation"])
    rot = math.radians(contract.number(pose["rotation_deg"], -360, 360) % 360)
    cosine, sine = math.cos(rot), math.sin(rot)

    def point(x, y, snap=False):
        if snap:
            x, y = sx + (x-gx), sy + (y-gy)
        x, y = x-px, y-py
        return [round(px+tx+cosine*x-sine*y, 12), round(py+ty+sine*x+cosine*y, 12)]

    def transformed(layer):
        l = copy.deepcopy(layer)
        snap = l["id"] in child
        for key in ("path", "clip"):
            if key in l:
                l[key] = [[op, *(v for i in range(0, len(args), 2)
                                  for v in point(args[i], args[i+1], snap))]
                          for op, *args in l[key]]
        paints = (l["fill"], l["stroke"]["paint"] if l["stroke"] is not None else None)
        for paint in paints:
            if paint is None:
                continue
            if paint["kind"] == "linear":
                paint["start"] = point(*paint["start"], snap)
                paint["end"] = point(*paint["end"], snap)
            elif paint["kind"] == "radial":
                paint["center"] = point(*paint["center"], snap)
        return l

    # The hand can have layers both behind and in front of the tool. Never reorder.
    result = {**scene, "layers": [
        transformed(layer) if layer["id"] in parent or layer["id"] in child
        else copy.deepcopy(layer) for layer in scene["layers"]
    ]}
    contract.validate(result)
    return result, point(sx, sy)


def attachment_preview(request):
    scene, anchor = apply(request)
    source = json.dumps(request, sort_keys=True, separators=(",", ":"),
                        ensure_ascii=True, allow_nan=False).encode()
    return {**preview(scene), "attachment": {"schema": SCHEMA, "anchor": anchor,
            "request": copy.deepcopy(request), "request_sha256": hashlib.sha256(source).hexdigest()}}
