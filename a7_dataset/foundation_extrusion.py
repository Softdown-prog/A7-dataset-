"""Lift one closed foundation path into a native watertight polygon solid.

The authoring bridge does not change the original 2D program or mesh engine.
"""
import math
from collections import Counter
from copy import deepcopy

from . import foundation_geometry as foundation
from . import foundation_preview as raster
from . import foundation_transform as affine
from . import foundation_region as regions
from .volume_engine.volume_region_prism import section_area, partition
from .volume_engine import volume_boolean_prism as sampled
from .canvas_geometry import fields, number, vector, apply
from .volume_engine.volumetric import mesh

FAMILIES = tuple(f for f in foundation.FAMILIES if f not in raster.OPEN)
CONTRACT = "A7_FOUNDATION_EXTRUSION_V1"
SOURCE_FIELDS = ("family","program","transform","offset","thickness",
                 "curve_segments","color","camera")


def capabilities():
    return {"contract":CONTRACT,"families":list(FAMILIES),
            "sourceFields":list(SOURCE_FIELDS),"recipeContract":"A7_VOLUMETRIC_V1",
            "curveSegments":[8,128],"straightCurveSegments":None,
            "thicknessRange":[0,10],"thicknessMinimumExclusive":True,
            "plane":"XZ","mapping":"X=x-0.5,Z=0.5-y,Y=0",
            "depthAxis":"Y","depthPlacement":"centered",
            "supportsHoles":False,"supportsBooleanRegions":False,
            "supportsExactRectangularRegions":True,"supportsSampledShapeBooleans":True,
            "booleanMeshResolutions":list(sampled.RESOLUTIONS),
            "optionalSourceFields":["region","shape_boolean","mesh_resolution"],
            "colorFormat":"RGB8","raster":False}


def boundary(family,program,segments):
    commands=program["commands"]
    args=commands[0]["args"]
    if family in ("circle","ellipse"):
        raster.require(type(segments) is int and 8<=segments<=128,
                       "curve_segments must be 8..128 for curves")
        cx,cy,rx=args[:3]
        ry,angle=(rx,0) if family=="circle" else args[3:5]
        ca,sa=math.cos(angle),math.sin(angle)
        points=[]
        for i in range(segments):
            t=math.tau*i/segments
            x,y=rx*math.cos(t),ry*math.sin(t)
            points.append([cx+x*ca-y*sa,cy+x*sa+y*ca])
        return points
    raster.require(segments is None,"curve_segments must be null for straight paths")
    if family=="rectangle":
        x,y,w,h=args
        return [[x,y],[x+w,y],[x+w,y+h],[x,y+h]]
    return [c["args"] for c in commands[:-1]]


def solve(source):
    raster.require(isinstance(source,dict) and set(SOURCE_FIELDS)<=source.keys() and
                   not source.keys()-set(SOURCE_FIELDS)-{"region","shape_boolean","mesh_resolution"},"invalid extrusion fields")
    raster.require(not ("region" in source and "shape_boolean" in source) and
                   ("mesh_resolution" in source)==("shape_boolean" in source),
                   "incompatible region or mesh resolution fields")
    family=source["family"]
    raster.require(isinstance(family,str) and family in FAMILIES,"closed foundation required")
    program=source["program"]
    raster.validate(family,program,32,
                    {"fill":[255,255,255,255],"stroke":None,"stroke_width":0},1)
    matrix=affine.validate_matrix(source["transform"])
    dx,dy=vector(source["offset"],2)
    raster.require(-1<=dx<=1 and -1<=dy<=1,"offset outside layer domain")
    thickness=number(source["thickness"])
    raster.require(0<thickness<=10,"thickness must be greater than 0 and at most 10")
    points=[]
    cells=None
    sampled_boolean="shape_boolean" in source
    if sampled_boolean:
        raster.require(source["curve_segments"] is None,"sampled boolean uses mesh_resolution, not curve_segments")
        resolution=source["mesh_resolution"]
        boundary_count,area=sampled.metrics(family,program,source["shape_boolean"],resolution,matrix)
        part={"id":"extruded","kind":"booleanPrism","material":"surface",
              "family":family,"program":deepcopy(program),"shapeBoolean":deepcopy(source["shape_boolean"]),
              "meshResolution":resolution,"canvasTransform":list(matrix),"canvasOffset":[dx,dy],
              "thickness":thickness}
    elif "region" in source:
        raster.require(family=="rectangle" and source["curve_segments"] is None,
                       "exact region extrusion requires rectangle and null curve_segments")
        cells=regions.resolve(source)["cells_grid"]
        quads,edges2d=partition(cells)
        boundary_count=len({p for edge in edges2d for p in edge})
        area=section_area(cells,matrix)
        part={"id":"extruded","kind":"regionPrism","material":"surface",
              "cellsGrid":cells,"canvasTransform":list(matrix),"canvasOffset":[dx,dy],
              "thickness":thickness}
    else:
        for point in boundary(family,program,source["curve_segments"]):
            x,y=apply(matrix,point)
            points.append([x+dx-.5,0,.5-y-dy])
        boundary_count=len(points)
        area=abs(sum(a[0]*b[2]-b[0]*a[2] for a,b in zip(points,points[1:]+points[:1])))/2
        part={"id":"extruded","kind":"polygonSolid","material":"surface",
              "points":points,"thickness":thickness,"offset":0}
    color=source["color"]
    raster.require(isinstance(color,list) and len(color)==3 and
                   all(type(c) is int and 0<=c<=255 for c in color),"expected RGB8")
    recipe={"contract":"A7_VOLUMETRIC_V1",
            "materials":{"surface":list(color)},"camera":deepcopy(source["camera"]),
            "parts":[part]}
    # Native mesh() validates the camera, coordinates, triangulation and bounds.
    triangles=mesh(recipe)
    edges=Counter()
    vertices=set()
    for _,_,face in triangles:
        vertices.update(face)
        for a,b in zip(face,face[1:]+face[:1]):
            edges[tuple(sorted((a,b)))]+=1
    n=boundary_count
    raster.require(all(count==2 for count in edges.values()) and
                   (sampled_boolean or cells is not None or (len(vertices)==2*n and len(triangles)==4*n-4)),
                   "extrusion did not produce a closed manifold")
    raster.require(area>0,"degenerate extruded area")
    return {"contract":CONTRACT,"recipe":recipe,
            "source_sha256":foundation.digest(foundation.canonical(source)),
            "program_sha256":foundation.digest(foundation.canonical(program)),
            "recipe_sha256":foundation.digest(foundation.canonical(recipe)),
            "metrics":{"boundary_vertices":n,"vertices":len(vertices),
                       "triangles":len(triangles),"edges":len(edges),
                       "closed_edge_incidence":True,"section_area":area,
                       "volume":area*thickness,
                       "curve_approximation":sampled_boolean or family in ("circle","ellipse"),
                       **({"mesh_resolution":source["mesh_resolution"],"section_approximation":True}
                          if sampled_boolean else {})},
            "runtime_promotion":False}
