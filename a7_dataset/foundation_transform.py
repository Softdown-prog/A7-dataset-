"""Non-destructive affine layer transforms using the Lot 002 authoring kernel."""
from . import canvas_geometry as canvas

IDENTITY = (1, 0, 0, 1, 0, 0)
# Explicit numerical domain of the raster authoring adapter, not a dataset limit.
# Bound coordinates before tessellation/Pillow integer conversion.
MAX_COEFFICIENT = 64
PARAMETERS = {
    "translate": ["offset"],
    "rotate": ["angle", "pivot"],
    "uniform_scale": ["scale", "pivot"],
    "anisotropic_scale": ["scale", "pivot"],
    "reflect": ["axis_angle", "pivot"],
    "shear": ["shear_x", "pivot"],
    "compose": ["first", "second"],
    "inverse": ["matrix"],
}


def validate_matrix(value):
    m = canvas.vector(value, 6)
    canvas.require(all(abs(v) <= MAX_COEFFICIENT for v in m),
                   "layer matrix coefficient outside raster domain")
    canvas.require(abs(canvas.determinant(m)) > 1e-10, "singular layer matrix")
    return m


def capabilities():
    return {"operations": PARAMETERS, "identity": list(IDENTITY),
            "matrixOrder": "a,b,c,d,e,f", "compositionOrder": "operation_after_current",
            "coordinateSystem": canvas.COORD, "angleUnit": "radians",
            "coefficientRange": [-MAX_COEFFICIENT, MAX_COEFFICIENT],
            "minAbsDeterminantExclusive": 1e-10,
            "offsetOrder": "after_matrix", "strokeUnit": "output_pixels"}


def solve(source):
    canvas.fields(source, ["operation", "parameters", "current"])
    op = source["operation"]
    canvas.require(isinstance(op, str) and op in PARAMETERS, "unsupported layer operation")
    current = validate_matrix(source["current"])
    delta = validate_matrix(canvas.matrix(op, source["parameters"]))
    result = validate_matrix(canvas.compose(current, delta))
    return {"matrix": result, "operation_matrix": delta,
            "determinant": canvas.determinant(result)}
