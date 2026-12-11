"""Explicit, deterministic authoring operations migrated from Asset Forge.

This API does not render, generate corpus rows or modify the asset library.
"""
import math

from . import canvas_geometry, region_geometry, foundation_authoring, foundation_transform, foundation_region, foundation_shape_boolean, foundation_extrusion

SCHEMA = "A7_GEOMETRY_OPERATION_V1"
REGION_OPERATIONS = (*region_geometry.BOOL, "segment_relation", "circle_boundary_relation")


def capabilities():
    return {"schema": SCHEMA,
            "endpoint": "/api/v1/geometry-operation",
            "canvas": list(canvas_geometry.FAMILIES),
            "foundation": foundation_authoring.capabilities(),
            "layer_transform": foundation_transform.capabilities(),
            "layer_region": foundation_region.capabilities(),
            "layer_shape_boolean": foundation_shape_boolean.capabilities(),
            "foundation_extrusion": foundation_extrusion.capabilities(),
            "region": list(REGION_OPERATIONS),
            "raster": False}


def _finite(value):
    if isinstance(value, dict):
        for item in value.values():
            _finite(item)
    elif isinstance(value, list):
        for item in value:
            _finite(item)
    elif type(value) in (int, float) and not math.isfinite(value):
        raise ValueError("nonfinite geometry result")


def execute(data):
    if (not isinstance(data, dict) or set(data) != {"schema", "kernel", "source"}
            or data["schema"] != SCHEMA or not isinstance(data["source"], dict)):
        raise ValueError("expected geometry operation envelope")
    kernel = data["kernel"]
    if kernel == "canvas":
        result = canvas_geometry.solve(data["source"])
    elif kernel == "foundation":
        result = foundation_authoring.solve(data["source"])
    elif kernel == "layer_transform":
        result = foundation_transform.solve(data["source"])
    elif kernel == "layer_region":
        result = foundation_region.inspect(data["source"])
    elif kernel == "layer_shape_boolean":
        result = foundation_shape_boolean.inspect(data["source"])
    elif kernel == "foundation_extrusion":
        result = foundation_extrusion.solve(data["source"])
    elif kernel == "region":
        result = region_geometry.solve(data["source"])
    else:
        raise ValueError("unsupported geometry kernel")
    _finite(result)
    return {"schema": SCHEMA, "kernel": kernel, "result": result,
            "art_approved": False, "training_approved": False}
