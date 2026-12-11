"""Exact rectangle region operations for editable foundation layers.

Reuse the original integer-grid kernel. Internal partition edges cancel
before painting. No raster subtraction or mutation of the source program.
"""
from PIL import Image, ImageDraw

from . import region_geometry as region
from . import foundation_geometry as foundation
from . import foundation_preview as raster
from . import foundation_transform as affine
from .canvas_geometry import fields, apply

GRID = region.GRID


def capabilities():
    return {"operations": list(region.BOOL), "grid": GRID,
            "baseFamily": "rectangle", "fields": ["operation", "b_rect_grid"],
            "space": "before_transform_and_offset",
            "representation": "exact_rectangular_partition",
            "outline": "external_and_hole_boundaries", "emptyAllowed": True}


def base_rectangle(program):
    x, y, w, h = program["commands"][0]["args"]
    scaled = [v*GRID for v in (x,y,x+w,y+h)]
    values = [round(v) for v in scaled]
    # Only accommodate binary float roundoff; no geometric snapping.
    raster.require(all(abs(a-b) <= 1e-9 for a,b in zip(scaled,values)),
                   "region base rectangle must lie on the 1/1000 grid")
    return region.rectangle(values)


def resolve(layer):
    raster.require(layer["family"] == "rectangle", "region requires a rectangle base")
    spec = layer["region"]
    fields(spec, ["operation","b_rect_grid"])
    op = spec["operation"]
    raster.require(isinstance(op,str) and op in region.BOOL, "invalid region operation")
    a = base_rectangle(layer["program"])
    b = region.rectangle(spec["b_rect_grid"])
    return region.region(op,a,b)


def boundary_edges(cells):
    """Cancel shared grid edges of the partition, including hole boundaries."""
    edges = set()
    for x,y,X,Y in cells:
        points = [(x,y),(X,y),(X,Y),(x,Y)]
        for a,b in zip(points,points[1:]+points[:1]):
            edge = tuple(sorted((a,b)))
            if edge in edges:
                edges.remove(edge)
            else:
                edges.add(edge)
    return sorted(edges)


def rasterize(layer,size,ss):
    fill,stroke,width = raster.validate(layer["family"],layer["program"],size,layer["style"],ss)
    cells = resolve(layer)["cells_grid"]
    resolution = size*ss
    image = Image.new("RGBA",(resolution,resolution))
    if not cells:
        return image
    matrix = layer.get("transform",affine.IDENTITY)
    dx,dy = layer["offset"]

    def xy(point):
        x,y = apply(matrix,[point[0]/GRID,point[1]/GRID])
        return ((x+dx)*resolution-.5,(y+dy)*resolution-.5)

    if fill is not None:
        mask = Image.new("L",image.size)
        draw = ImageDraw.Draw(mask)
        for x,y,X,Y in cells:
            draw.polygon([xy(p) for p in ((x,y),(X,y),(X,Y),(x,Y))],fill=255)
        raster._paint(image,mask,fill)
        mask.close()
    if stroke is not None:
        mask = Image.new("L",image.size)
        draw = ImageDraw.Draw(mask)
        pixels = max(1,round(width*ss))
        radius = (pixels-1)/2
        edges = boundary_edges(cells)
        for a,b in edges:
            draw.line([xy(a),xy(b)],fill=255,width=pixels)
        for point in sorted({p for edge in edges for p in edge}):
            x,y = xy(point)
            draw.ellipse((x-radius,y-radius,x+radius,y+radius),fill=255)
        raster._paint(image,mask,stroke)
        mask.close()
    return image


def inspect(source):
    """Resolve a candidate region before changing the editor's layer."""
    fields(source, ["program","region"])
    program = source["program"]
    fields(program, ["schema","coordinates","commands"])
    commands = program["commands"]
    raster.require(isinstance(commands,list) and len(commands)==1,
                   "expected a single rectangle command")
    fields(commands[0], ["op","args"])
    raster.require(commands[0]["op"]=="rect" and isinstance(commands[0]["args"],list),
                   "expected rectangle program")
    foundation.validate_program("rectangle",program)
    a = base_rectangle(program)
    layer = {"family":"rectangle","program":program,"region":source["region"]}
    result = resolve(layer)
    cells = result["cells_grid"]
    return {"region":source["region"],"a_rect_grid":a,
            "cells_grid":cells,"area_grid2":sum(region.area(c) for c in cells),
            "boundary_edges":[[list(a),list(b)] for a,b in boundary_edges(cells)],
            "program_sha256":foundation.digest(foundation.canonical(program))}
