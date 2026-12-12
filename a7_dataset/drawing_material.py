"""Seeded vector surface accents for the Drawing Lab (not PBR textures)."""
import copy
import math
import random

from . import drawing_lab as dl, drawing_material_surface as surface

SCHEMA = "A7_DRAWING_MATERIAL_V1"
SCHEMA_V2 = "A7_DRAWING_MATERIAL_V2"
SCHEMA_V3 = "A7_DRAWING_MATERIAL_V3"
FAMILIES = ("wood", "stone", "metal", "leather", "fabric", "organic")
FIELDS = {"schema", "source", "prefix", "family", "seed", "count", "strength"}


def parameters(recipe):
    if not isinstance(recipe, dict) or recipe.get("schema") not in (SCHEMA, SCHEMA_V2, SCHEMA_V3):
        raise ValueError("invalid drawing material recipe")
    expected = FIELDS
    if recipe["schema"] != SCHEMA:
        expected = FIELDS | {"detail_scale", "contrast", "relief", "light"}
        expected |= {"angle_deg"} if recipe["schema"] == SCHEMA_V2 else {"axis", "radii"}
    if set(recipe) != expected:
        raise ValueError("invalid drawing material fields")
    if recipe["schema"] != SCHEMA:
        if recipe["schema"] == SCHEMA_V2:
            if not -360 <= dl.number(recipe["angle_deg"]) <= 360:
                raise ValueError("material angle outside -360 to 360 degrees")
        else:
            surface.frame(recipe["axis"],recipe["radii"])
        if not .25 <= dl.number(recipe["detail_scale"]) <= 2:
            raise ValueError("detail scale outside 0.25 to 2")
        for key in ("contrast", "relief"):
            if not 0 <= dl.number(recipe[key]) <= 1:
                raise ValueError("material contrast and relief must be 0 to 1")
        lx, ly = dl.pair(recipe["light"])
        if math.hypot(lx, ly) < .001:
            raise ValueError("material light must be nonzero")
    for key in ("source", "prefix"):
        value = recipe[key]
        if not isinstance(value, str) or not dl.ID.fullmatch(value):
            raise ValueError("invalid material ID")
    if len(recipe["prefix"]) > 45:
        raise ValueError("material prefix must leave room for a numbered suffix")
    if recipe["family"] not in FAMILIES:
        raise ValueError("unknown material family")
    if type(recipe["seed"]) is not int or not 0 <= recipe["seed"] < 2**32:
        raise ValueError("seed must be an unsigned 32-bit integer")
    if type(recipe["count"]) is not int or not 2 <= recipe["count"] <= 24:
        raise ValueError("expected 2 to 24 material accents")
    if not 0 < dl.number(recipe["strength"]) <= 1:
        raise ValueError("strength must be greater than 0 and at most 1")
    return recipe


def tone(color, light, amount):
    target = 255 if light else 0
    return "#" + "".join(f"{round(c+(target-c)*amount):02x}" for c in color)


def _shape(family, i, count, rng):
    """Return closed polygons in normalized local bounds, independently of raster size."""
    u, v = rng.uniform(.12,.88), rng.uniform(.12,.88)
    if family == "wood":
        # Long, softly undulating grain ribbons, not a noise overlay.
        u = (i+.5)/count
        wave = min(.055,.42/count)
        half = min(.008,.18/count)
        phase = rng.uniform(0,math.tau)
        edge = [[u+wave*math.sin(phase+j*.8),j/8] for j in range(9)]
        return [[x-half,y] for x,y in edge]+[[x+half,y] for x,y in reversed(edge)]
    if family == "metal":
        # Short parallel burnished marks, narrow across the grain.
        length = rng.uniform(.1,.32)
        half = rng.uniform(.002,.007)
        return [[u-length/2,v],[u-length*.25,v-half],[u+length/2,v],[u+length*.25,v+half]]
    if family == "fabric":
        # Alternating warp and weft, distributed over the source.
        vertical = i%2 == 0
        n = (count+1)//2 if vertical else count//2
        pos = (i//2+.5)/n
        half = min(.009,.16/n)
        if vertical:
            return [[pos-half,0],[pos+half,0],[pos+half,1],[pos-half,1]]
        return [[0,pos-half],[1,pos-half],[1,pos+half],[0,pos+half]]
    if family == "stone":
        # Small irregular facets.
        rx,ry = rng.uniform(.035,.105),rng.uniform(.035,.105)
        return [[u+rx*rng.uniform(.65,1)*math.cos(j*math.tau/6),
                 v+ry*rng.uniform(.65,1)*math.sin(j*math.tau/6)] for j in range(6)]
    if family == "leather":
        # Fine irregular creases and pores.
        rx,ry = rng.uniform(.012,.055),rng.uniform(.006,.024)
        return [[u-rx,v],[u-rx*.15,v-ry],[u+rx,v-ry*.25],[u+rx*.15,v+ry]]
    # Rounded organic mottling. The polygon approximation is intentionally editable.
    rx,ry = rng.uniform(.04,.105),rng.uniform(.025,.095)
    phase = rng.uniform(0,math.tau)
    return [[u+rx*(.85+.15*math.sin(3*a+phase))*math.cos(a),
             v+ry*(.85+.15*math.sin(3*a+phase))*math.sin(a)]
            for a in (j*math.tau/12 for j in range(12))]


def _oriented_points(points, bounds, angle_deg, detail_scale):
    """Rotate a texture frame covering the visible bounding box in pixel space.

    Long wood/fabric ribbons cover the rotated frame; the clip, not the
    texture frame, defines the material silhouette. Scale acts per accent.
    """
    x0,y0,x1,y1 = bounds
    cx,cy = (x0+x1)/2,(y0+y1)/2
    a = math.radians(angle_deg % 360)
    c,s = math.cos(a),math.sin(a)
    fw = abs(c)*(x1-x0)+abs(s)*(y1-y0)
    fh = abs(s)*(x1-x0)+abs(c)*(y1-y0)
    mx = sum(p[0] for p in points)/len(points)
    my = sum(p[1] for p in points)/len(points)
    result = []
    for u,v in points:
        x = (mx + (u-mx)*detail_scale - .5)*fw
        y = (my + (v-my)*detail_scale - .5)*fh
        result.append([round(cx+c*x-s*y,6),round(cy+s*x+c*y,6)])
    return result


def _relief_gradient(points, color, light, relief):
    """Paint a directional bright/dark transition across one accent."""
    if relief == 0:
        return None
    lx,ly = light
    length = math.hypot(lx,ly)
    ux,uy = lx/length,ly/length
    cx = sum(p[0] for p in points)/len(points)
    cy = sum(p[1] for p in points)/len(points)
    projections = [(x-cx)*ux+(y-cy)*uy for x,y in points]
    lo,hi = min(projections),max(projections)
    if hi-lo < .002:
        return None
    # Light points toward the brighter side in scene coordinates.
    start = [round(cx+lo*ux,6),round(cy+lo*uy,6)]
    end = [round(cx+hi*ux,6),round(cy+hi*uy,6)]
    rgb = dl.rgb(color)
    return {"start":start,"end":end,"stops":[
        {"offset":0,"color":tone(rgb,False,.35*relief)},
        {"offset":.5,"color":color},
        {"offset":1,"color":tone(rgb,True,.40*relief)}]}


def plan(scene, recipe):
    parameters(recipe)
    dl.validate(scene)
    layers = scene["layers"]
    index = next((i for i,l in enumerate(layers) if l["id"] == recipe["source"]), None)
    if index is None:
        raise ValueError("material source not found")
    source = layers[index]
    if not source["visible"] or source["opacity"] != 1 or any(
        s.get("alpha",1) != 1 for s in (source.get("gradient") or {}).get("stops", [])
    ):
        raise ValueError("material source must have visible opaque fill")
    clips = [{"id":source["id"],"mode":"intersect"},*copy.deepcopy(source.get("clips") or [])]
    if len(clips) > 4:
        raise ValueError("material source uses all four clip slots")
    count = recipe["count"]
    if len(layers)+count > dl.MAX_LAYERS:
        raise ValueError("material exceeds layer budget")
    outline = dl.outline(source)
    # Generate only within visible scene bounds; the mask retains the actual silhouette.
    x0 = max(0,min(p[0] for p in outline))
    y0 = max(0,min(p[1] for p in outline))
    x1 = min(scene["width"],max(p[0] for p in outline))
    y1 = min(scene["height"],max(p[1] for p in outline))
    if x1-x0 < 4 or y1-y0 < 4:
        raise ValueError("material source has insufficient visible bounds")
    rng = random.Random(recipe["seed"])
    color = dl.rgb(source["fill"])
    family = recipe["family"]
    v2 = recipe["schema"] == SCHEMA_V2
    v3 = recipe["schema"] == SCHEMA_V3
    spec = surface.frame(recipe["axis"],recipe["radii"]) if v3 else None
    generated = []
    for i in range(count):
        pts = _shape(family,i,count,rng)
        light = i%3 == 0
        contrast = (.20 if family in ("fabric","leather") else .35) * rng.uniform(.65,1)
        # Preserve the exact V1 random draw sequence and output.
        if v2 or v3:
            contrast *= recipe["contrast"]
        layer = {"id":f'{recipe["prefix"]}_{i:02d}',"kind":"polygon","fill":tone(color,light,contrast),
                 "opacity":round(recipe["strength"]*rng.uniform(.55,.9),6),"visible":True,
                 "points":[[round(x0+(x1-x0)*x,6),round(y0+(y1-y0)*y,6)] for x,y in pts],
                 "clips":copy.deepcopy(clips)}
        if v2 or v3:
            if v3:
                layer["points"] = surface.map_accent(pts,spec,recipe["detail_scale"])
            elif recipe["angle_deg"] % 360 != 0 or recipe["detail_scale"] != 1:
                layer["points"] = _oriented_points(pts,(x0,y0,x1,y1),recipe["angle_deg"],recipe["detail_scale"])
            gradient = _relief_gradient(layer["points"],layer["fill"],recipe["light"],recipe["relief"])
            if gradient is not None:
                layer["gradient"] = gradient
        if source.get("group") is not None:
            layer["group"] = source["group"]
        generated.append(layer)
    final = layers[:index+1]+generated+layers[index+1:]
    dl.validate({**scene,"layers":final})
    ops = []
    for i,layer in enumerate(generated):
        ops.extend([{"op":"add","layer":layer},{"op":"move","id":layer["id"],"index":index+1+i}])
    return ops
