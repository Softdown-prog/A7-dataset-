"""Explicit authoring of the ten foundation families, without corpus sampling.

Preserves the original curriculum program format and validation. Authoring
inputs are parameters, never a seed, target sample or corpus path.
"""
import math

from . import foundation_geometry as foundation
from .canvas_geometry import fields, number, vector, program

PARAMETERS = {
    "point": ("position",),
    "segment": ("start", "end"),
    "polyline": ("vertices",),
    "quadratic": ("control_points",),
    "cubic": ("control_points",),
    "circle": ("center", "radius"),
    "ellipse": ("center", "radii", "angle"),
    "rectangle": ("origin", "width", "height"),
    "triangle": ("vertices",),
    "regular_polygon": ("center", "radius", "angle", "sides"),
}


def capabilities():
    return {"families": {name: list(PARAMETERS[name]) for name in foundation.FAMILIES},
            "program": foundation.PROGRAM, "coordinates": "normalized_xy_y_down",
            "coordinateMargin": [.01, .99],
            "polylineVertices": [3, 6], "regularPolygonSides": [5, 10],
            "minimumPolygonAreaExclusive": .001,
            "minimumSegmentLengthExclusive": 1e-5,
            "angleUnit": "radians", "raster": False}


def solve(source):
    """Construct one explicit shape, validating with the original Lot 001 rules."""
    fields(source, ["family", "parameters"])
    family = source["family"]
    foundation.require(isinstance(family, str) and family in PARAMETERS,
                       "unsupported foundation family")
    params = source["parameters"]
    fields(params, PARAMETERS[family])
    commands = []

    def emit(op, *args):
        commands.append({"op": op, "args": list(args)})

    def path(points, closed=False):
        emit("moveTo", *points[0])
        for p in points[1:]:
            emit("lineTo", *p)
        if closed:
            emit("closePath")

    def vertices(key, low, high):
        values = params[key]
        foundation.require(isinstance(values, list) and low <= len(values) <= high,
                           "invalid vertex count")
        return [vector(p, 2) for p in values]

    if family == "point":
        emit("moveTo", *vector(params["position"], 2))
    elif family == "segment":
        path([vector(params["start"], 2), vector(params["end"], 2)])
    elif family == "polyline":
        path(vertices("vertices", 3, 6))
    elif family in ("quadratic", "cubic"):
        count = 3 if family == "quadratic" else 4
        pts = vertices("control_points", count, count)
        foundation.require(foundation.distance(pts[0], pts[-1]) > 1e-5,
                           "degenerate curve chord")
        emit("moveTo", *pts[0])
        emit("quadraticCurveTo" if count == 3 else "bezierCurveTo",
             *(v for p in pts[1:] for v in p))
    elif family == "circle":
        x, y = vector(params["center"], 2)
        emit("arc", x, y, number(params["radius"]), 0, foundation.TAU, False)
        emit("closePath")
    elif family == "ellipse":
        x, y = vector(params["center"], 2)
        rx, ry = vector(params["radii"], 2)
        emit("ellipse", x, y, rx, ry, number(params["angle"]), 0, foundation.TAU, False)
        emit("closePath")
    elif family == "rectangle":
        emit("rect", *vector(params["origin"], 2),
             number(params["width"]), number(params["height"]))
    elif family == "triangle":
        path(vertices("vertices", 3, 3), True)
    else:
        cx, cy = vector(params["center"], 2)
        radius, angle = number(params["radius"]), number(params["angle"])
        sides = params["sides"]
        foundation.require(type(sides) is int and 5 <= sides <= 10 and radius > 0,
                           "invalid regular polygon")
        # Same polar construction as the curriculum, without its seed or
        # eight-decimal sampling quantization.
        pts = [[cx + radius*math.cos(angle + i*foundation.TAU/sides),
                cy + radius*math.sin(angle + i*foundation.TAU/sides)]
               for i in range(sides)]
        path(pts, True)
    result = program(commands)
    foundation.validate_program(family, result)
    return {"family": family, "program": result,
            "program_sha256": foundation.digest(foundation.canonical(result))}
