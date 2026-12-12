"""Opt-in analytic corner normals for the native rounded convex bevel.

Each contour edge has its own normal strip; no smoothing across mitered
corners, separate parts, or unrelated surfaces. Geometry is unchanged.
"""
import math
from .volume_geometry import cross, normalize, subtract


def _normal(face):
    a,b,c=face
    vector=cross(subtract(b,a),subtract(c,a))
    length=math.hypot(*vector)
    if not math.isfinite(length) or length<=0:
        raise ValueError("Degenerate bevel shading face")
    return tuple(v/length for v in vector)


def rounded_corner_normals(recipe,triangles):
    """Map global triangle indices to three world-space shading normals.

    Native polygonSolid emits two caps followed by paired side triangles
    per ring and contour edge. Use the actual world-space cap and central
    side normals so rotated/translated parts are handled without a second mesh.
    """
    selected={p["id"]:p for p in recipe["parts"] if p.get("smoothNormals") is True}
    if not selected:
        return {}
    grouped={name:[] for name in selected}
    for i,(name,_,face) in enumerate(triangles):
        if name in grouped:
            grouped[name].append((i,face))
    result={}
    for name,part in selected.items():
        faces=grouped[name]
        n=len(part["points"])
        s=part["bevelSegments"]
        first=2*(n-2)
        if len(faces)!=4*(s+1)*n-4:
            raise ValueError("Unexpected rounded bevel triangle count for smoothing")
        low=_normal(faces[0][1])
        high=_normal(faces[n-2][1])
        for edge in range(n):
            side=_normal(faces[first+2*(s*n+edge)][1])
            ring_normals=[]
            for r in range(2*s+2):
                if r==0:
                    normal=low
                elif r==2*s+1:
                    normal=high
                elif r in (s,s+1):
                    normal=side
                else:
                    lower=r<s
                    step=r if lower else 2*s+1-r
                    theta=math.pi*step/(2*s)
                    cap=low if lower else high
                    normal=normalize(tuple(math.cos(theta)*a+math.sin(theta)*b for a,b in zip(cap,side)))
                ring_normals.append(normal)
            for r in range(2*s+1):
                if r==s:
                    continue  # planar central strip already has the exact face normal
                a,b=ring_normals[r:r+2]
                index=first+2*(r*n+edge)
                result[faces[index][0]]=(a,a,b)
                result[faces[index+1][0]]=(a,b,b)
    return result


def interpolate(normals,u,v,w,flip=False):
    n=normalize(tuple(u*a+v*b+w*c for a,b,c in zip(*normals)))
    return tuple(-x for x in n) if flip else n
