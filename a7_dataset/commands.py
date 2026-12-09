"""Versioned drawing commands; data only, never eval or exec."""
from copy import deepcopy
import math
from .geometry import EXTENDED_SPLITS
from .composition import validate_object, number, vector
from .materials import validate_material
from .render import fields

SCHEMA = "A7_DRAW_COMMANDS_V1"

def validate_primitive(p):
    keys = {"formula", "size", "rx", "ry", "depth", "angle", "color",
            "light", "ambient", "specular"}
    if "material" in p:
        keys.add("material")
    if (set(p) != keys or p["formula"] not in EXTENDED_SPLITS
            or type(p["size"]) is not int or not 32 <= p["size"] <= 256
            or not all(number(p[k], .025, .85) for k in ("rx", "ry", "depth"))
            or not number(p["angle"], -math.pi, math.pi)
            or not vector(p["color"], 3, 0, 255)
            or not vector(p["light"], 3, -1, 1)
            or abs(sum(v*v for v in p["light"]) - 1) > 1e-6
            or p["light"][2] <= 0
            or not all(number(p[k], 0, 1) for k in ("ambient", "specular"))):
        raise ValueError("invalid primitive")
    if "material" in p:
        validate_material(p)

def encode(recipe):
    if "parts" not in recipe:
        validate_primitive(recipe)
        ops = [{"op": "surface", "params": deepcopy(recipe)}]
    else:
        validate_object(recipe)
        header = {k: deepcopy(v) for k, v in recipe.items() if k not in ("parts", "sockets")}
        ops = [{"op": "begin_object", "params": header}]
        ops.extend({"op": "add_part", "params": deepcopy(p)} for p in recipe["parts"])
        if recipe["version"] == 2:
            ops.extend({"op": "contact", "params": deepcopy(s)} for s in recipe["sockets"])
        ops.append({"op": "end_object", "params": {}})
    return {"schema": SCHEMA, "commands": ops}

def decode(program):
    if not isinstance(program, dict) or set(program) != {"schema", "commands"} or program["schema"] != SCHEMA:
        raise ValueError("unknown command contract")
    ops = program["commands"]
    if not isinstance(ops, list) or not 1 <= len(ops) <= 33:
        raise ValueError("invalid command count")
    if any(not isinstance(c, dict) or set(c) != {"op", "params"} or not isinstance(c["params"], dict) for c in ops):
        raise ValueError("invalid command")
    if len(ops) == 1 and ops[0]["op"] == "surface":
        recipe = deepcopy(ops[0]["params"])
    elif ops[0]["op"] == "begin_object" and ops[-1] == {"op": "end_object", "params": {}}:
        recipe = deepcopy(ops[0]["params"])
        if "parts" in recipe or "sockets" in recipe:
            raise ValueError("unexpected header fields")
        recipe["parts"] = []
        if recipe.get("version") == 2:
            recipe["sockets"] = []
        contact_started = False
        for c in ops[1:-1]:
            if c["op"] == "add_part" and not contact_started:
                recipe["parts"].append(deepcopy(c["params"]))
            elif c["op"] == "contact" and "sockets" in recipe:
                contact_started = True
                recipe["sockets"].append(deepcopy(c["params"]))
            else:
                raise ValueError("unexpected command order")
    else:
        raise ValueError("invalid command sequence")
    if encode(recipe) != program:
        raise ValueError("noncanonical program")
    # Validate geometry and actual contacts, not merely syntax.
    fields(recipe)
    return recipe
