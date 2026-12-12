"""Deterministic 2.5D parallel extrusion of convex, opaque planar faces."""
import math

from . import drawing_lab as dl, drawing_sessions as ds


def plan(scene, layer_id, offset, light, prefix):
    ds.checked_id(layer_id)
    ds.checked_id(prefix)
    dx,dy=dl.pair(offset)
    lx,ly=dl.pair(light)
    if not 0.5<=math.hypot(dx,dy)<=128 or math.hypot(lx,ly)<0.001:
        raise ValueError("invalid extrusion offset or light")
    light_len=math.hypot(lx,ly)
    index=next((i for i,l in enumerate(scene["layers"]) if l["id"]==layer_id),None)
    if index is None:
        raise ValueError("layer not found")
    front=scene["layers"][index]
    if front["kind"] not in ("rect","polygon") or not front["visible"] or front["opacity"]!=1:
        raise ValueError("extrusion requires a visible opaque rectangle or convex polygon")
    pts=dl.outline(front)
    n=len(pts)
    if not 3<=n<=32:
        raise ValueError("extrusion requires 3 to 32 vertices")
    # Every other vertex must be strictly on the same side of each directed edge.
    # This rejects self-intersections, duplicate vertices and concave polygons.
    sign=None
    for i in range(n):
        a,b=pts[i],pts[(i+1)%n]
        ex,ey=b[0]-a[0],b[1]-a[1]
        if math.hypot(ex,ey)<0.001:
            raise ValueError("degenerate edge")
        for j,c in enumerate(pts):
            if j in (i,(i+1)%n):
                continue
            cross=ex*(c[1]-a[1])-ey*(c[0]-a[0])
            if abs(cross)<1e-7:
                raise ValueError("strictly convex polygon required")
            side=1 if cross>0 else -1
            if sign is None:
                sign=side
            elif side!=sign:
                raise ValueError("strictly convex polygon required")
    color=dl.rgb(front["fill"])
    ops=[]
    for i,(a,b) in enumerate(zip(pts,pts[1:]+pts[:1])):
        ex,ey=b[0]-a[0],b[1]-a[1]
        length=math.hypot(ex,ey)
        nx,ny=sign*ey/length,-sign*ex/length
        if nx*dx+ny*dy<=1e-7:
            continue
        # Ambient + diffuse; no cast shadows or hidden surface reconstruction.
        shade=0.35+0.45*max(0,(nx*lx+ny*ly)/light_len)
        fill="#"+"".join(f"{round(c*shade):02x}" for c in color)
        ident=ds.checked_id(f"{prefix}_{i}")
        face={"id":ident,"kind":"polygon","fill":fill,"opacity":1,"visible":True,
              "points":[list(a),list(b),[b[0]+dx,b[1]+dy],[a[0]+dx,a[1]+dy]]}
        dl.validate({"schema":dl.SCHEMA,"width":scene["width"],"height":scene["height"],"layers":[face]})
        ops.extend([{"op":"add","layer":face},{"op":"move","id":ident,"index":index}])
        index+=1
    if not ops:
        raise ValueError("no visible extrusion faces")
    if len(scene["layers"])+len(ops)//2>dl.MAX_LAYERS:
        raise ValueError("scene layer budget exceeded")
    return ops
