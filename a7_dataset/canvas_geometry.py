"""Deterministic Canvas affine and Bezier operations; no raster or model."""
import math

PROGRAM = "A7_CANVAS_GEOMETRY_V1"
COORD = "normalized_xy_y_down"
AFFINE = ("translate", "rotate", "uniform_scale", "anisotropic_scale", "reflect", "shear", "compose", "inverse")
FAMILIES = AFFINE + ("quadratic_split", "cubic_split")
ARITY = {"moveTo": 2, "lineTo": 2, "quadraticCurveTo": 4, "bezierCurveTo": 6, "closePath": 0}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def number(x):
    require(type(x) in (int, float) and math.isfinite(x), "nonfinite or invalid number")
    return x


def vector(x, n):
    require(isinstance(x, list) and len(x) == n, "invalid vector")
    return [number(v) for v in x]


def fields(x, keys):
    require(isinstance(x, dict) and set(x) == set(keys), "invalid fields")


def apply(m, p):
    a, b, c, d, e, f = m
    x, y = p
    return [a*x + c*y + e, b*x + d*y + f]


def determinant(m):
    return m[0]*m[3] - m[1]*m[2]


def compose(first, second):
    # Columns of second @ first, including the translation column.
    a, b, c, d, e, f = first
    x, y = apply(second, [e, f])
    return [second[0]*a + second[2]*b, second[1]*a + second[3]*b,
            second[0]*c + second[2]*d, second[1]*c + second[3]*d, x, y]


def inverse(m):
    a, b, c, d, e, f = m
    k = determinant(m)
    require(abs(k) > 1e-10, "singular matrix")
    return [d/k, -b/k, -c/k, a/k, (c*f-d*e)/k, (b*e-a*f)/k]


def matrix(op, p):
    if op == "translate":
        fields(p, ["offset"])
        return [1, 0, 0, 1, *vector(p["offset"], 2)]
    if op == "compose":
        fields(p, ["first", "second"])
        return compose(vector(p["first"], 6), vector(p["second"], 6))
    if op == "inverse":
        fields(p, ["matrix"])
        return inverse(vector(p["matrix"], 6))
    key = {"rotate": "angle", "uniform_scale": "scale", "anisotropic_scale": "scale", "reflect": "axis_angle", "shear": "shear_x"}[op]
    fields(p, [key, "pivot"])
    x, y = vector(p["pivot"], 2)
    v = p[key]
    if op == "rotate":
        a, b = math.cos(number(v)), math.sin(v)
        linear = [a, b, -b, a]
    elif op == "reflect":
        # Reflection through a unit axis: 2 uu^T - I.
        a, b = math.cos(number(v)), math.sin(v)
        linear = [2*a*a-1, 2*a*b, 2*a*b, 2*b*b-1]
    elif op == "uniform_scale":
        linear = [number(v), 0, 0, v]
    elif op == "anisotropic_scale":
        a, b = vector(v, 2)
        linear = [a, 0, 0, b]
    else:
        linear = [1, 0, number(v), 1]
    u, v = apply([*linear, 0, 0], [x, y])
    return [*linear, x-u, y-v]


def program(commands):
    return {"schema": PROGRAM, "coordinates": COORD, "commands": commands}


def validate_program(p):
    fields(p, ["schema", "coordinates", "commands"])
    require(p["schema"] == PROGRAM and p["coordinates"] == COORD, "invalid Canvas contract")
    cs = p["commands"]
    require(isinstance(cs, list) and 1 <= len(cs) <= 1024, "invalid path size")
    for c in cs:
        fields(c, ["op", "args"])
        require(c["op"] in ARITY, "unsupported Canvas command")
        vector(c["args"], ARITY[c["op"]])
    require(cs[0]["op"] == "moveTo", "path must start with moveTo")
    return cs


def transform_program(m, p):
    """Transform explicit path points and control points, preserving topology."""
    m = vector(m, 6)
    return program([{"op": c["op"], "args": [v for i in range(0, len(c["args"]), 2)
                    for v in apply(m, c["args"][i:i+2])]} for c in validate_program(p)])


def curve_program(points):
    return program([{"op": "moveTo", "args": points[0]},
                    {"op": "quadraticCurveTo" if len(points) == 3 else "bezierCurveTo",
                     "args": [v for p in points[1:] for v in p]}])


def subdivide(points, t):
    """de Casteljau construction, both sides in their own [0,1] domain."""
    require(len(points) in (3, 4) and 0 < number(t) < 1, "invalid subdivision")
    level = [vector(p, 2) for p in points]
    left, right = [level[0]], [level[-1]]
    while len(level) > 1:
        level = [[a + t*(b-a) for a, b in zip(p, q)] for p, q in zip(level, level[1:])]
        left.append(level[0])
        right.insert(0, level[-1])
    return left, right


def solve(source):
    """Only the source shape and operation; never receives the expected target."""
    op = source.get("operation")
    require(op in FAMILIES, "unknown operation")
    if op in AFFINE:
        fields(source, ["operation", "source", "parameters"])
        m = matrix(op, source["parameters"])
        require(abs(determinant(m)) > 1e-10, "singular transform")
        return {"matrix": m, "program": transform_program(m, source["source"])}
    fields(source, ["operation", "control_points", "t"])
    points = source["control_points"]
    require(isinstance(points, list) and len(points) == (3 if op == "quadratic_split" else 4), "wrong curve degree")
    left, right = subdivide(points, source["t"])
    return {"left": curve_program(left), "right": curve_program(right),
            "left_control_points": left, "right_control_points": right}
