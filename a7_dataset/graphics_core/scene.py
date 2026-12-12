"""Strict declarative vector scene contract. No renderer dependency."""
import math
import re

SCHEMA = "A7_GRAPHICS_SCENE_V1"
MAX_LAYERS = 128
MAX_COMMANDS = 4096
MAX_PIXEL_LAYERS = 64 * 1024 * 1024
ARITY = {"M": 2, "L": 2, "Q": 4, "C": 6, "Z": 0}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fields(obj, required, optional=()):
    require(isinstance(obj, dict) and set(required) <= obj.keys()
            and not obj.keys() - set(required) - set(optional), "invalid fields")


def number(value, lo, hi):
    require(type(value) in (int, float) and lo <= value <= hi
            and math.isfinite(value), "invalid numeric value")
    return value


def point(value):
    require(isinstance(value, list) and len(value) == 2, "invalid point")
    return tuple(number(v, -2, 3) for v in value)


def rgba(value):
    require(isinstance(value, list) and len(value) == 4
            and all(type(v) is int and 0 <= v <= 255 for v in value), "invalid RGBA")


def path(commands, closed=False):
    require(isinstance(commands, list) and 2 <= len(commands) <= MAX_COMMANDS,
            "invalid path length")
    active = False
    segments = 0
    for cmd in commands:
        require(isinstance(cmd, list) and len(cmd) >= 1 and isinstance(cmd[0], str)
                and cmd[0] in ARITY and len(cmd) == 1 + ARITY[cmd[0]], "invalid path command")
        op = cmd[0]
        for v in cmd[1:]:
            number(v, -2, 3)
        if op == "M":
            require(not active or (not closed and segments > 0), "unfinished contour")
            active, segments = True, 0
        elif op == "Z":
            require(active and segments >= 1, "invalid close")
            active = False
        else:
            require(active, "path must start with M")
            segments += 1
    require((not active) or (not closed and segments > 0), "unclosed or empty contour")
    return len(commands)


def paint(value):
    require(isinstance(value, dict), "invalid paint")
    kind = value.get("kind")
    if kind == "solid":
        fields(value, ("kind", "rgba"))
        rgba(value["rgba"])
        return
    require(kind in ("linear", "radial"), "unknown paint kind")
    if kind == "linear":
        fields(value, ("kind", "start", "end", "stops"))
        require(point(value["start"]) != point(value["end"]), "degenerate gradient")
    else:
        fields(value, ("kind", "center", "radius", "stops"))
        point(value["center"])
        number(value["radius"], .001, 5)
    stops = value["stops"]
    require(isinstance(stops, list) and 2 <= len(stops) <= 16, "invalid gradient stops")
    previous = -1
    for stop in stops:
        fields(stop, ("at", "rgba"))
        at = number(stop["at"], 0, 1)
        require(at > previous, "gradient stops must increase")
        rgba(stop["rgba"])
        previous = at
    require(stops[0]["at"] == 0 and previous == 1, "gradient must cover 0..1")


def validate(scene):
    fields(scene, ("schema", "size", "layers"))
    require(scene["schema"] == SCHEMA, "invalid graphics schema")
    size, layers = scene["size"], scene["layers"]
    require(type(size) is int and 32 <= size <= 1024, "invalid size")
    require(isinstance(layers, list) and 1 <= len(layers) <= MAX_LAYERS,
            "invalid layer count")
    require(size * size * len(layers) <= MAX_PIXEL_LAYERS, "preview pixel-layer budget exceeded")
    ids, count = set(), 0
    for layer in layers:
        require(isinstance(layer, dict), "invalid layer")
        kind = layer.get("kind")
        common = ("id", "kind", "opacity", "visible")
        if kind == "foundation":
            fields(layer, common + ("geometry",))
            from .. import foundation_composition as legacy
            legacy.validate({"schema": legacy.SCHEMA, "size": size, "supersample": 1,
                             "layers": [layer["geometry"]]})
        else:
            require(kind == "path", "unsupported layer kind")
            fields(layer, common + ("path", "fill", "stroke"), ("clip", "fill_rule"))
            rule = layer.get("fill_rule", "even_odd")
            require(rule in ("even_odd", "winding"), "invalid fill rule")
            fill, stroke = layer["fill"], layer["stroke"]
            require(fill is not None or stroke is not None, "paint required")
            count += path(layer["path"], closed=fill is not None)
            if fill is not None:
                paint(fill)
            if stroke is not None:
                fields(stroke, ("paint", "width"))
                paint(stroke["paint"])
                number(stroke["width"], .25, size)
            if "clip" in layer:
                count += path(layer["clip"], closed=True)
        ident = layer["id"]
        require(isinstance(ident, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", ident)
                and ident not in ids, "invalid or duplicate layer id")
        ids.add(ident)
        number(layer["opacity"], 0, 1)
        require(type(layer["visible"]) is bool, "invalid visibility")
        require(count <= MAX_COMMANDS, "scene path command budget exceeded")
    return scene
