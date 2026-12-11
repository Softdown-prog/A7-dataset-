"""Sampled set algebra on closed, declarative foundation geometry.

Analytic membership (not PNG alpha) on the common supersampled grid.
This is intentionally not a vector path-boolean solver.
"""
import math

import numpy as np
from PIL import Image, ImageDraw

from . import foundation_geometry as foundation
from . import foundation_preview as raster
from . import foundation_transform as affine
from . import region_geometry as region
from .canvas_geometry import fields, inverse

FAMILIES = tuple(f for f in foundation.FAMILIES if f not in raster.OPEN)
BLOCK_ROWS = 64


def capabilities():
    return {"operations": list(region.BOOL), "families": list(FAMILIES),
            "fields": ["operation","operand"], "operandFields": ["family","program"],
            "space": "before_transform_and_offset",
            "representation": "analytic_membership_on_supersampled_grid",
            "outline": "sampled_region_boundary", "emptyAllowed": True,
            "exactVector": False}


def validate(layer,size,ss):
    raster.require(layer["family"] in FAMILIES, "closed base shape required")
    raster.require("region" not in layer, "region and shape_boolean are mutually exclusive")
    spec=layer["shape_boolean"]
    fields(spec, ["operation","operand"])
    raster.require(isinstance(spec["operation"],str) and spec["operation"] in region.BOOL,
                   "invalid shape boolean operation")
    b=spec["operand"]
    fields(b, ["family","program"])
    raster.require(isinstance(b["family"],str) and b["family"] in FAMILIES,
                   "closed operand shape required")
    raster.validate(b["family"],b["program"],size,
                    {"fill":[255,255,255,255],"stroke":None,"stroke_width":0},ss)
    return spec


def _membership(family,program,x,y):
    commands=program["commands"]
    a=commands[0]["args"]
    if family=="rectangle":
        left,top,w,h=a
        return (x>=left)&(x<=left+w)&(y>=top)&(y<=top+h)
    if family in ("circle","ellipse"):
        cx,cy,rx=a[:3]
        ry,angle=(rx,0) if family=="circle" else a[3:5]
        dx,dy=x-cx,y-cy
        ca,sa=math.cos(angle),math.sin(angle)
        u,v=dx*ca+dy*sa,-dx*sa+dy*ca
        return (u/rx)**2+(v/ry)**2<=1
    # Even-odd membership for the closed line paths. Horizontal edges
    # do not participate in the ray crossing, preventing division by zero.
    points=[c["args"] for c in commands[:-1]]
    inside=np.zeros(np.broadcast_shapes(x.shape,y.shape),dtype=bool)
    for (ax,ay),(bx,by) in zip(points,points[1:]+points[:1]):
        if ay!=by:
            inside ^= ((ay>y)!=(by>y)) & (x < ax+(y-ay)*(bx-ax)/(by-ay))
    return inside


def _combine(a,b,operation):
    if operation=="union":
        return a|b
    if operation=="intersection":
        return a&b
    if operation=="difference":
        return a&~b
    return a^b


def _coverage(layer,resolution,pad):
    """Generate binary coverage in row blocks; no full float coordinate grids."""
    spec=layer["shape_boolean"]
    operand=spec["operand"]
    matrix=inverse(list(layer.get("transform",affine.IDENTITY)))
    a,b,c,d,e,f=matrix
    dx,dy=layer["offset"]
    side=resolution+2*pad
    x=(np.arange(side,dtype=np.float64)[None,:]-pad+.5)/resolution-dx
    mask=Image.new("L",(side,side))
    for start in range(0,side,BLOCK_ROWS):
        end=min(start+BLOCK_ROWS,side)
        y=(np.arange(start,end,dtype=np.float64)[:,None]-pad+.5)/resolution-dy
        u=a*x+c*y+e
        v=b*x+d*y+f
        ma=_membership(layer["family"],layer["program"],u,v)
        mb=_membership(operand["family"],operand["program"],u,v)
        result=_combine(ma,mb,spec["operation"])
        block=Image.fromarray(result.astype(np.uint8)*255)
        mask.paste(block,(0,start))
        block.close()
    return mask


def _runs(line):
    """Half-open spans of true samples in a one-dimensional array."""
    edges=np.flatnonzero(np.diff(np.r_[False,line,False]))
    return zip(edges[::2],edges[1::2])


def _outline(coverage,resolution,pad,pixels):
    """Stroke the actual occupancy boundary, not either operand's outline.

    Padding means clipping the canvas never creates an artificial contour.
    The boundary is quantized to sample-cell edges; round caps join runs.
    """
    values=np.asarray(coverage)
    mask=Image.new("L",(resolution,resolution))
    draw=ImageDraw.Draw(mask)
    radius=(pixels-1)/2

    def paint(a,b):
        draw.line([a,b],fill=255,width=pixels)
        for x,y in (a,b):
            draw.ellipse((x-radius,y-radius,x+radius,y+radius),fill=255)

    for i in range(1,values.shape[0]):
        y=i-pad-.5
        for start,end in _runs(values[i-1]!=values[i]):
            paint((start-pad-.5,y),(end-pad-.5,y))
    for i in range(1,values.shape[1]):
        x=i-pad-.5
        for start,end in _runs(values[:,i-1]!=values[:,i]):
            paint((x,start-pad-.5),(x,end-pad-.5))
    return mask


def rasterize(layer,size,ss):
    fill,stroke,width=raster.validate(layer["family"],layer["program"],size,layer["style"],ss)
    validate(layer,size,ss)
    resolution=size*ss
    pixels=max(1,round(width*ss)) if stroke is not None else 0
    pad=math.ceil(pixels/2)+2 if pixels else 0
    coverage=_coverage(layer,resolution,pad)
    image=Image.new("RGBA",(resolution,resolution))
    try:
        if fill is not None:
            mask=coverage.crop((pad,pad,pad+resolution,pad+resolution))
            raster._paint(image,mask,fill)
            mask.close()
        if stroke is not None:
            mask=_outline(coverage,resolution,pad,pixels)
            raster._paint(image,mask,stroke)
            mask.close()
    finally:
        coverage.close()
    return image


def inspect(source):
    """Validate both declarative operands without rasterizing or estimating area."""
    fields(source, ["family","program","shape_boolean"])
    family=source["family"]
    raster.require(isinstance(family,str) and family in FAMILIES,
                   "closed base shape required")
    raster.validate(family,source["program"],32,
                    {"fill":[255,255,255,255],"stroke":None,"stroke_width":0},1)
    spec=validate(source,32,1)
    return {"shape_boolean":spec,
            "program_sha256":foundation.digest(foundation.canonical(source["program"])),
            "operand_sha256":foundation.digest(foundation.canonical(spec["operand"]["program"])),
            "representation":capabilities()["representation"]}
