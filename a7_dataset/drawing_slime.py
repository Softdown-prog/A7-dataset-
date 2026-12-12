"""Original seeded, static viscous silhouettes (not fluid simulation)."""
import math
import random

from . import drawing_lab as dl
from .drawing_material import tone

SCHEMA = "A7_DRAWING_SLIME_V1"
FIELDS = {"schema","layer_id","center","size","color","seed","lobes",
          "viscosity","surface_tension","translucency","light"}


def parameters(recipe):
    if not isinstance(recipe,dict) or set(recipe)!=FIELDS or recipe["schema"]!=SCHEMA:
        raise ValueError("invalid slime recipe")
    ident=recipe["layer_id"]
    if not isinstance(ident,str) or not dl.ID.fullmatch(ident):
        raise ValueError("invalid slime layer ID")
    dl.pair(recipe["center"])
    w,h=dl.pair(recipe["size"])
    if not 8<=w<=256 or not 8<=h<=256:
        raise ValueError("slime nominal dimensions must be 8 to 256 pixels")
    dl.rgb(recipe["color"])
    if type(recipe["seed"]) is not int or not 0<=recipe["seed"]<2**32:
        raise ValueError("invalid slime seed")
    if type(recipe["lobes"]) is not int or not 2<=recipe["lobes"]<=6:
        raise ValueError("expected 2 to 6 lobes")
    for key in ("viscosity","surface_tension","translucency"):
        if not 0<=dl.number(recipe[key])<=1:
            raise ValueError("slime parameters must be 0 to 1")
    lx,ly=dl.pair(recipe["light"])
    if math.hypot(lx,ly)<.001:
        raise ValueError("slime light must be nonzero")
    return recipe


def make_layer(recipe):
    parameters(recipe)
    cx,cy=recipe["center"]
    w,h=recipe["size"]
    rx,ry=w/2,h/2
    rng=random.Random(recipe["seed"])
    phase,secondary=rng.uniform(0,math.tau),rng.uniform(0,math.tau)
    tension=recipe["surface_tension"]
    viscosity=recipe["viscosity"]
    # Bounded positive radial function: one continuous star-shaped contour.
    # Higher tension reduces lobes; higher viscosity reduces the gravity bulge.
    amplitude=.04+.15*(1-tension)
    sag=.025+.11*(1-viscosity)
    points=[]
    for i in range(64):
        a=i*math.tau/64
        radius=1+amplitude*math.cos(recipe["lobes"]*a+phase)
        radius+=.035*(1-tension)*math.cos((recipe["lobes"]+1)*a+secondary)
        radius+=sag*math.sin(a)
        points.append([round(cx+rx*radius*math.cos(a),6),
                       round(cy+ry*radius*math.sin(a),6)])
    lx,ly=recipe["light"]
    norm=math.hypot(lx,ly)
    center=[round(cx+.28*rx*lx/norm,6),round(cy+.28*ry*ly/norm,6)]
    radius=round(max(math.dist(center,p) for p in points),6)
    rgb=dl.rgb(recipe["color"])
    trans=recipe["translucency"]
    # A single layer avoids double-alpha buildup between overlapping lobes.
    return {"id":recipe["layer_id"],"kind":"polygon","points":points,
            "fill":recipe["color"],"visible":True,"opacity":round(1-.65*trans,6),
            "gradient":{"center":center,"radius":radius,"stops":[
                {"offset":0,"color":tone(rgb,True,.70),"alpha":1},
                {"offset":.18,"color":tone(rgb,True,.35),"alpha":1},
                {"offset":.53,"color":recipe["color"],"alpha":1-.10*trans},
                {"offset":.82,"color":tone(rgb,False,.22),"alpha":1-.25*trans},
                {"offset":1,"color":tone(rgb,False,.48),"alpha":1-.40*trans}]}}


def plan(scene,recipe):
    dl.validate(scene)
    layer=make_layer(recipe)
    dl.validate({**scene,"layers":[*scene["layers"],layer]})
    return [{"op":"add","layer":layer}]
