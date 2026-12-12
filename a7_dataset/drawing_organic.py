"""Editable tapered tube with rounded caps and analytic cross-section lighting.

This is a planar silhouette with painted 2.5D lighting, not a 3D mesh.
"""
import math

from . import drawing_lab as dl, drawing_sessions as ds

SCHEMA = "A7_ORGANIC_TUBE_V1"
FIELDS = {"schema","layer_id","start","end","radii","fill","light","ambient"}
KAPPA = 4*(math.sqrt(2)-1)/3


def parameters(recipe):
    if not isinstance(recipe,dict) or set(recipe)!=FIELDS or recipe["schema"]!=SCHEMA:
        raise ValueError("invalid organic tube recipe")
    ds.checked_id(recipe["layer_id"])
    a,b=dl.pair(recipe["start"]),dl.pair(recipe["end"])
    ra,rb=dl.pair(recipe["radii"])
    if not 1<=ra<=128 or not 1<=rb<=128:
        raise ValueError("tube radii must be 1 to 128 pixels")
    dx,dy=b[0]-a[0],b[1]-a[1]
    length=math.hypot(dx,dy)
    if length<max(ra,rb) or length>1024:
        raise ValueError("tube axis length must be at least the larger radius and at most 1024")
    color=dl.rgb(recipe["fill"])
    light=recipe["light"]
    if not isinstance(light,list) or len(light)!=3:
        raise ValueError("expected XYZ light")
    lx,ly,lz=map(dl.number,light)
    norm=math.sqrt(lx*lx+ly*ly+lz*lz)
    if norm<0.001 or lz<0:
        raise ValueError("nonzero light in the front hemisphere required")
    ambient=dl.number(recipe["ambient"])
    if not 0<=ambient<=1:
        raise ValueError("ambient must be 0 to 1")
    u=(dx/length,dy/length)
    n=(-u[1],u[0])
    return a,b,ra,rb,length,u,n,color,(lx/norm,ly/norm,lz/norm),ambient


def make_layer(recipe):
    a,b,ra,rb,length,u,n,color,light,ambient=parameters(recipe)
    def point(origin, axial, across):
        return [origin[0]+u[0]*axial+n[0]*across,
                origin[1]+u[1]*axial+n[1]*across]
    def cubic(c1,c2,end):
        return c1+c2+end
    k=KAPPA
    start=point(a,0,ra)
    # Smooth taper, tangent to each circular cap.
    segments=[
        cubic(point(a,length/3,ra),point(b,-length/3,rb),point(b,0,rb)),
        cubic(point(b,k*rb,rb),point(b,rb,k*rb),point(b,rb,0)),
        cubic(point(b,rb,-k*rb),point(b,k*rb,-rb),point(b,0,-rb)),
        cubic(point(b,-length/3,-rb),point(a,length/3,-ra),point(a,0,-ra)),
        cubic(point(a,-k*ra,-ra),point(a,-ra,-k*ra),point(a,-ra,0)),
        cubic(point(a,-ra,k*ra),point(a,-k*ra,ra),start),
    ]
    # Fixed scene-space cross-section across the widest radius.
    # A tapered section has approximate, not locally renormalized, illumination.
    radius=max(ra,rb)
    lateral=light[0]*n[0]+light[1]*n[1]
    stops=[]
    for i in range(13):
        t=i/12
        s=2*t-1
        z=math.sqrt(max(0,1-s*s))
        diffuse=max(0,min(1,s*lateral+z*light[2]))
        shade=ambient+(1-ambient)*diffuse
        stops.append({"offset":t,"color":"#"+"".join(f"{round(c*shade):02x}" for c in color)})
    return {"id":recipe["layer_id"],"kind":"bezier","start":start,"segments":segments,
            "fill":recipe["fill"],"opacity":1,"visible":True,
            "gradient":{"start":point(a,0,-radius),"end":point(a,0,radius),"stops":stops}}


def plan(scene, recipe):
    dl.validate(scene)
    layer=make_layer(recipe)
    # Validate against the full scene before touching persistent state.
    dl.validate({**scene,"layers":[*scene["layers"],layer]})
    return [{"op":"add","layer":layer}]
