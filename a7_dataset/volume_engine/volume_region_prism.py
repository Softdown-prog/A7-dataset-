"""Watertight extrusion of a conforming rectangular grid partition.

The two caps share vertices across cells. Only exposed directed edges
become side walls, including hole walls. No overlapping cell solids.
"""
from collections import Counter
import math

from ..canvas_geometry import apply, determinant, number, require, vector
from ..foundation_transform import validate_matrix
from ..region_geometry import GRID, rectangle, area
from .volume_geometry import cross, subtract


def partition(cells):
    require(isinstance(cells,list) and 1<=len(cells)<=9,
            "region prism requires 1..9 nonempty grid cells")
    cells=sorted(tuple(rectangle(cell)) for cell in cells)
    require(len(set(cells))==len(cells),"duplicate region cell")
    xs=sorted({v for cell in cells for v in (cell[0],cell[2])})
    ys=sorted({v for cell in cells for v in (cell[1],cell[3])})
    require(len(xs)<=4 and len(ys)<=4,"expected two-rectangle partition")
    xintervals=set(zip(xs,xs[1:]))
    yintervals=set(zip(ys,ys[1:]))
    quads=[]
    exposed={}
    for x,y,X,Y in cells:
        require((x,X) in xintervals and (y,Y) in yintervals,
                "nonconforming or overlapping region cells")
        q=((x,y),(X,y),(X,Y),(x,Y))
        quads.append(q)
        for a,b in zip(q,q[1:]+q[:1]):
            key=tuple(sorted((a,b)))
            if key in exposed:
                require(exposed.pop(key)==(b,a),"inconsistent region edge")
            else:
                exposed[key]=(a,b)
    boundary=sorted(exposed.values())
    degree=Counter(p for edge in boundary for p in edge)
    require(all(v==2 for v in degree.values()),
            "point-touching region has non-manifold boundary")
    return quads,boundary


def region_prism(cells,matrix,offset,thickness):
    quads,boundary=partition(cells)
    return extrude_partition(quads,boundary,GRID,matrix,offset,thickness)


def extrude_partition(quads,boundary,grid,matrix,offset,thickness):
    """Extrude conforming oriented quads and exposed directed boundary."""
    matrix=validate_matrix(matrix)
    dx,dy=vector(offset,2)
    require(-1<=dx<=1 and -1<=dy<=1,"invalid canvas offset")
    thickness=number(thickness)
    require(0<thickness<=10,"invalid region thickness")
    points=sorted({p for q in quads for p in q})
    index={p:i for i,p in enumerate(points)}
    plane=[]
    for x,y in points:
        X,Y=apply(matrix,[x/grid,y/grid])
        p=(X+dx-.5,.5-Y-dy)
        require(all(abs(v)<=20 for v in p),"region coordinate outside native bounds")
        plane.append(p)
    n=len(points)
    vertices=[(x,depth,z) for depth in (-thickness/2,thickness/2) for x,z in plane]
    faces=[]
    for q in quads:
        a,b,c,d=(index[p] for p in q)
        faces.extend(((c,b,a),(d,c,a),(a+n,b+n,c+n),(a+n,c+n,d+n)))
    for p,q in boundary:
        a,b=index[p],index[q]
        faces.extend(((a,b,b+n),(a,b+n,a+n)))
    if determinant(matrix)<0:
        faces=[(c,b,a) for a,b,c in faces]
    incidence=Counter()
    directed=Counter()
    for face in faces:
        a,b,c=(vertices[i] for i in face)
        require(math.hypot(*cross(subtract(b,a),subtract(c,a)))>=1e-10,
                "region triangle below native raster tolerance")
        for u,v in zip(face,face[1:]+face[:1]):
            incidence[tuple(sorted((u,v)))]+=1
            directed[(u,v)]+=1
    require(len(set(vertices))==len(vertices) and
            all(count==2 and directed[(a,b)]==directed[(b,a)]==1
                for (a,b),count in incidence.items()),"invalid closed region mesh")
    return vertices,faces


def section_area(cells,matrix):
    return sum(area(c) for c in cells)*abs(determinant(matrix))/GRID**2
