"""Runtime boundary for agent-authored JSON; reject invalid fields without coercion."""
import math
from typing import cast

from .volume_types import VolumeRecipe
from .volume_faceted import validate_rings
from .volume_region_prism import region_prism
from .volume_boolean_prism import boolean_prism


def fail(path: str, message: str) -> None:
    raise ValueError(f"{path}: {message}")


def obj(value: object, path: str) -> dict:
    if not isinstance(value, dict):
        fail(path, "Expected object")
    return cast(dict, value)


def fields(value: object, path: str, required: set[str], optional: set[str]) -> dict:
    data = obj(value, path)
    for key in sorted(required - data.keys()):
        fail(f"{path}.{key}", "Required field")
    for key in data:
        if key not in required | optional:
            fail(f"{path}.{key}", "Unknown field")
    return data


def number(value: object, path: str, low: float | None = None,
           high: float | None = None, *, integer: bool = False,
           exclusive_low: bool = False, exclusive_high: bool = False) -> None:
    if type(value) not in ((int,) if integer else (int, float)):
        fail(path, "Expected integer" if integer else "Expected finite number")
    n = cast(float, value)
    try:
        finite = math.isfinite(n)
    except OverflowError:
        finite = False
    if not finite:
        fail(path, "Expected finite number")
    if low is not None and (n < low or exclusive_low and n == low):
        fail(path, f"Must be {'greater than' if exclusive_low else 'at least'} {low}")
    if high is not None and (n > high or exclusive_high and n == high):
        fail(path, f"Must be {'less than' if exclusive_high else 'at most'} {high}")


def array(value: object, path: str, minimum: int, maximum: int) -> list:
    if not isinstance(value, list) or not minimum <= len(value) <= maximum:
        fail(path, f"Expected array with {minimum}..{maximum} entries")
    return cast(list, value)


def vector(value: object, path: str, low: float | None = None,
           high: float | None = None, *, integer: bool = False,
           positive: bool = False) -> None:
    for i, item in enumerate(array(value, path, 3, 3)):
        number(item, f"{path}[{i}]", low, high, integer=integer, exclusive_low=positive)


def identifier(value: object, path: str) -> None:
    if not isinstance(value, str) or not value.isidentifier():
        fail(path, "Expected identifier")


def validate_part(value: object, path: str, materials: dict) -> None:
    part = obj(value, path)
    common = {"id", "kind", "material"}
    kind = part.get("kind")
    if kind == "tube":
        fields(part, path, common | {"points", "radii"}, {"sides"})
    elif kind == "torus":
        fields(part, path, common | {"center", "majorRadius", "minorRadius"},
               {"rotation", "majorSegments", "minorSegments"})
    elif kind in ("cylinder", "frustum"):
        radial = {"radius"} if kind == "cylinder" else {"bottomRadius", "topRadius"}
        fields(part, path, common | {"center", "height", "sides"} | radial,
               {"scale", "rotation", "phase"})
    elif kind == "booleanPrism":
        fields(part,path,common | {"family","program","shapeBoolean","meshResolution",
                                  "canvasTransform","canvasOffset","thickness"},{"depthCenter"})
        try:
            boolean_prism(part["family"],part["program"],part["shapeBoolean"],part["meshResolution"],
                          part["canvasTransform"],part["canvasOffset"],part["thickness"])
        except ValueError as error:
            fail(path,str(error))
    elif kind == "regionPrism":
        fields(part,path,common | {"cellsGrid","canvasTransform","canvasOffset","thickness"},{"depthCenter"})
        try:
            region_prism(part["cellsGrid"],part["canvasTransform"],part["canvasOffset"],part["thickness"])
        except ValueError as error:
            fail(path,str(error))
    elif kind == "polygonSolid":
        fields(part, path, common | {"points", "thickness"}, {"offset", "center", "rotation", "bevel", "bevelSegments", "smoothNormals"})
    elif kind == "icosphere":
        fields(part, path, common | {"center", "radii", "subdivisions"}, {"rotation"})
    elif kind == "bezierTube":
        fields(part, path, common | {"points", "radii", "resolution", "bevelResolution"},
               {"fillCaps", "leftHandles", "rightHandles"})
    elif kind == "faceted":
        fields(part, path, common | {"center", "radii", "rings"}, {"rotation"})
        try:
            validate_rings(part["rings"])
        except ValueError as error:
            fail(path + ".rings", str(error))
    elif kind in ("box", "ellipsoid"):
        fields(part, path, common | {"center", "radii"}, {"rotation"})
    else:
        fail(path + ".kind", "Expected box, ellipsoid, tube, torus, cylinder, frustum, icosphere, bezierTube, polygonSolid, regionPrism, booleanPrism or faceted")
    identifier(part["id"], path + ".id")
    identifier(part["material"], path + ".material")
    if part["material"] not in materials:
        fail(path + ".material", "Unknown material")
    if kind in ("tube", "bezierTube"):
        points = array(part["points"], path + ".points", 2, 64)
        for i, point in enumerate(points):
            vector(point, f"{path}.points[{i}]", -20, 20)
        radii = array(part["radii"], path + ".radii", len(points), len(points))
        for i, radius in enumerate(radii):
            number(radius, f"{path}.radii[{i}]", 0, 10, exclusive_low=True)
        if "sides" in part:
            number(part["sides"], path + ".sides", 6, 32, integer=True)
        if kind == "bezierTube":
            number(part["resolution"], path + ".resolution", 1, 32, integer=True)
            number(part["bevelResolution"], path + ".bevelResolution", 0, 7, integer=True)
            if "fillCaps" in part and type(part["fillCaps"]) is not bool:
                fail(path + ".fillCaps", "Expected boolean")
            if ("leftHandles" in part) != ("rightHandles" in part):
                fail(path, "Explicit Bezier handles must be supplied in pairs")
            for key in ("leftHandles", "rightHandles"):
                if key in part:
                    for i, handle in enumerate(array(part[key], path + "." + key, len(points), len(points))):
                        vector(handle, f"{path}.{key}[{i}]", -40, 40)
    elif kind in ("regionPrism","booleanPrism"):
        number(part.get("depthCenter",0),path+".depthCenter",-20,20)
        if abs(part.get("depthCenter",0))+part["thickness"]/2>20:
            fail(path+".depthCenter","Depth extent exceeds native bounds")
    elif kind == "polygonSolid":
        for i, point in enumerate(array(part["points"], path + ".points", 3, 128)):
            vector(point, f"{path}.points[{i}]", -20, 20)
        number(part["thickness"], path + ".thickness", 0, 10, exclusive_low=True)
        if "bevel" in part:
            number(part["bevel"], path + ".bevel", 0, part["thickness"]/2,
                   exclusive_low=True, exclusive_high=True)
        if "bevelSegments" in part:
            if "bevel" not in part:
                fail(path+".bevelSegments","Requires bevel width")
            number(part["bevelSegments"],path+".bevelSegments",2,8,integer=True)
        if "smoothNormals" in part and (part["smoothNormals"] is not True or "bevelSegments" not in part):
            fail(path+".smoothNormals","Requires true and rounded bevel")
        number(part.get("offset", 0), path + ".offset", -1, 1)
        vector(part.get("center", [0, 0, 0]), path + ".center", -20, 20)
        vector(part.get("rotation", [0, 0, 0]), path + ".rotation")
    elif kind == "torus":
        vector(part["center"], path + ".center", -20, 20)
        number(part["majorRadius"], path + ".majorRadius", 0, 10, exclusive_low=True)
        number(part["minorRadius"], path + ".minorRadius", 0, 10, exclusive_low=True)
        if part["minorRadius"] >= part["majorRadius"]:
            fail(path + ".minorRadius", "Must be smaller than majorRadius")
        if part["majorRadius"] + part["minorRadius"] > 10:
            fail(path + ".majorRadius", "Outer radius must not exceed 10")
        for key, maximum in (("majorSegments", 64), ("minorSegments", 32)):
            if key in part:
                number(part[key], path + "." + key, 3, maximum, integer=True)
        if "rotation" in part:
            vector(part["rotation"], path + ".rotation")
    elif kind in ("cylinder", "frustum"):
        vector(part["center"], path + ".center", -20, 20)
        number(part["height"], path + ".height", 0, 20, exclusive_low=True)
        number(part["sides"], path + ".sides", 3, 128, integer=True)
        if kind == "cylinder":
            number(part["radius"], path + ".radius", 0, 10, exclusive_low=True)
        else:
            for key in ("bottomRadius", "topRadius"):
                number(part[key], path + "." + key, 0, 10)
            if not max(part["bottomRadius"], part["topRadius"]):
                fail(path, "At least one end radius must be positive")
        scale = part.get("scale", [1, 1, 1])
        vector(scale, path + ".scale", 0, 20, positive=True)
        radius = part["radius"] if kind == "cylinder" else max(part["bottomRadius"], part["topRadius"])
        if radius * max(scale[:2]) > 10 or part["height"] * scale[2] > 20:
            fail(path + ".scale", "Scaled extents exceed native bounds")
        if "rotation" in part:
            vector(part["rotation"], path + ".rotation")
        if "phase" in part:
            number(part["phase"], path + ".phase", -360, 360)
    else:
        vector(part["center"], path + ".center", -20, 20)
        vector(part["radii"], path + ".radii", 0, 10, positive=True)
        if kind == "icosphere":
            number(part["subdivisions"], path + ".subdivisions", 1, 5, integer=True)
        if "rotation" in part:
            vector(part["rotation"], path + ".rotation")


def validate_metadata(value: object, path: str = "recipe", *, draft: bool = False) -> dict:
    data = fields(value, path, {"contract", "materials", "camera"},
                  {"assetId", "materialProfiles", "lighting", "rig"})
    if data["contract"] != "A7_VOLUMETRIC_V1":
        fail(path + ".contract", "Unsupported volume contract")
    if "assetId" in data and (not isinstance(data["assetId"], str)
                             or not draft and not data["assetId"].strip()):
        fail(path + ".assetId", "Expected nonempty string")
    materials = obj(data["materials"], path + ".materials")
    if not materials and not draft:
        fail(path + ".materials", "Expected at least one material")
    for name, rgb in materials.items():
        p = f"{path}.materials.{name}"
        identifier(name, p)
        vector(rgb, p, 0, 255, integer=True)
    if not (draft and data["camera"] is None):
        p = path + ".camera"
        cam = fields(data["camera"], p, {"elevation", "span", "target"}, set())
        number(cam["elevation"], p + ".elevation", 0, 90,
               exclusive_low=True, exclusive_high=True)
        number(cam["span"], p + ".span", 0, 40, exclusive_low=True)
        vector(cam["target"], p + ".target")
    from .volume_relief import FIELDS as relief_fields, validate_relief
    profiles = obj(data.get("materialProfiles", {}), path + ".materialProfiles")
    bounds = {"roughness": (0, 1), "metallic": (0, 1), "emission": (0, 1),
              "frequency": (.1, 100), "contrast": (0, .5), "saturation": (0, 2),
              "rimStrength": (0, 1), "rimPower": (1, 8), "shadowAmbient": (0, 1)}
    for name, profile in profiles.items():
        p = f"{path}.materialProfiles.{name}"
        if name not in materials:
            fail(p, "Unknown material profile")
        profile = fields(profile, p, set(), set(bounds) | {"texture", "toneSteps", "mossCoverage", "mossColor"} | relief_fields)
        try:
            validate_relief(profile)
        except ValueError as error:
            fail(p,str(error))
        for key, (lo, hi) in bounds.items():
            if key in profile:
                number(profile[key], p + "." + key, lo, hi)
        if "toneSteps" in profile:
            number(profile["toneSteps"], p + ".toneSteps", 2, 16, integer=True)
        if "texture" in profile and profile["texture"] not in ("plain", "grain", "weave", "marble", "stone"):
            fail(p + ".texture", "Unknown texture")
        if "mossCoverage" in profile or "mossColor" in profile:
            if profile.get("texture") != "stone" or not {"mossCoverage", "mossColor"} <= profile.keys():
                fail(p, "Moss requires stone texture, coverage and color")
            number(profile["mossCoverage"], p + ".mossCoverage", 0, 1)
            vector(profile["mossColor"], p + ".mossColor", 0, 255, integer=True)
    p = path + ".lighting"
    light = fields(data.get("lighting", {}), p, set(),
                   {"direction", "ambient", "diffuse", "specular", "shadows"})
    if "direction" in light:
        vector(light["direction"], p + ".direction", -1, 1)
        if math.hypot(*light["direction"]) < 1e-10:
            fail(p + ".direction", "Degenerate vector")
    for key in ("ambient", "diffuse", "specular"):
        if key in light:
            number(light[key], p + "." + key, 0, 1)
    if "shadows" in light and type(light["shadows"]) is not bool:
        fail(p + ".shadows", "Expected boolean")
    if "rig" in data:
        from .volume_rig_spec import compile_rig
        compile_rig(data["rig"])
    return materials


def validate_recipe(value: object) -> VolumeRecipe:
    data = obj(value, "recipe")
    materials = validate_metadata({k: v for k, v in data.items() if k != "parts"})
    parts = array(data.get("parts"), "recipe.parts", 1, 256)
    ids: set[str] = set()
    new_triangles = 0
    for i, part in enumerate(parts):
        p = f"recipe.parts[{i}]"
        # Reject oversized sampled meshes before building them.
        if isinstance(part,dict) and part.get("kind")=="booleanPrism":
            number(part.get("meshResolution"),p+".meshResolution",16,128,integer=True)
            new_triangles += 12*part["meshResolution"]**2
            if new_triangles>300_000:
                fail(p,"sampled mesh budget exceeds 300000 triangles; no resolution is reduced")
        validate_part(part, p, materials)
        if part["kind"] in ("regionPrism","booleanPrism") and "rig" in data:
            fail(p, "prism part does not support rigs yet")
        if part.get("smoothNormals") is True and "rig" in data:
            fail(p,"Smooth rounded bevel does not support rigged recipes yet")
        if part["id"] in ids:
            fail(p + ".id", "Duplicate part ID")
        ids.add(part["id"])
        if part["kind"] == "polygonSolid" and "bevel" in part:
            new_triangles += 4*(part.get("bevelSegments",1)+1)*len(part["points"])-4
        if part["kind"] == "icosphere":
            new_triangles += 20 * 4 ** (part["subdivisions"] - 1)
        elif part["kind"] == "bezierTube":
            sides = 4 * (part["bevelResolution"] + 1)
            new_triangles += 2 * (len(part["points"]) - 1) * part["resolution"] * sides
            if part.get("fillCaps", True):
                new_triangles += 2 * (sides - 2)
        if new_triangles > 300_000:
            fail("recipe.parts", "New curved geometry exceeds 300000 triangles; no resolution is reduced")
    if "rig" in data:
        from .volume_rig_spec import compile_rig
        compile_rig(data["rig"], ids)
    return cast(VolumeRecipe, data)
