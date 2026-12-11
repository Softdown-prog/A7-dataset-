"""Sampled closed-shape booleans extruded as conforming cell meshes.

Samples are analytic local-space membership tests, not rendered image pixels.
Caps share grid vertices and only exposed edges produce walls.
"""
from collections import Counter

import numpy as np

from .. import foundation_shape_boolean as boolean
from .. import foundation_preview as raster
from ..canvas_geometry import require, determinant
from .volume_region_prism import extrude_partition

RESOLUTIONS=(16,32,64,128)


def partition(family,program,spec,resolution):
    require(type(resolution) is int and resolution in RESOLUTIONS,
            "boolean mesh resolution must be 16, 32, 64 or 128")
    source={"family":family,"program":program,"shape_boolean":spec}
    boolean.inspect(source)
    axis=(np.arange(resolution,dtype=np.float64)+.5)/resolution
    x,y=axis[None,:],axis[:,None]
    operand=spec["operand"]
    mask=boolean._combine(boolean._membership(family,program,x,y),
        boolean._membership(operand["family"],operand["program"],x,y),spec["operation"])
    require(bool(mask.any()),"empty sampled boolean region")
    quads=[]
    exposed={}
    for j,i in np.argwhere(mask):
        x,y=int(i),int(j)
        q=((x,y),(x+1,y),(x+1,y+1),(x,y+1))
        quads.append(q)
        for a,b in zip(q,q[1:]+q[:1]):
            key=tuple(sorted((a,b)))
            if key in exposed:
                require(exposed.pop(key)==(b,a),"inconsistent sampled edge")
            else:
                exposed[key]=(a,b)
    boundary=sorted(exposed.values())
    degree=Counter(p for edge in boundary for p in edge)
    require(all(v==2 for v in degree.values()),
            "sampled region has point-touching cells; choose another resolution or geometry")
    return quads,boundary


def boolean_prism(family,program,spec,resolution,matrix,offset,thickness):
    quads,boundary=partition(family,program,spec,resolution)
    vertices,faces=extrude_partition(quads,boundary,resolution,matrix,offset,thickness)
    return vertices,faces


def metrics(family,program,spec,resolution,matrix):
    quads,boundary=partition(family,program,spec,resolution)
    return len({p for edge in boundary for p in edge}), len(quads)*abs(determinant(matrix))/resolution**2
