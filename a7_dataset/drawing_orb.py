"""Static magical orb with editable core, optional halo and energy filaments."""
import math
import random

from . import drawing_lab as dl
from .drawing_material import tone

SCHEMA = "A7_DRAWING_ORB_V1"
FIELDS = {"schema","prefix","center","radius","color","opacity","core",
          "glow","filaments","seed","light"}


def parameters(recipe):
    if not isinstance(recipe,dict) or set(recipe)!=FIELDS or recipe["schema"]!=SCHEMA:
        raise ValueError("invalid orb recipe")
    prefix=recipe["prefix"]
    if not isinstance(prefix,str) or not dl.ID.fullmatch(prefix) or len(prefix)>40:
        raise ValueError("invalid orb prefix")
    dl.pair(recipe["center"])
    if not 3<=dl.number(recipe["radius"])<=128:
        raise ValueError("invalid orb radius")
    dl.rgb(recipe["color"])
    for key in ("opacity","core","glow"):
        if not 0<=dl.number(recipe[key])<=1:
            raise ValueError("orb controls must be 0 to 1")
    if type(recipe["filaments"]) is not int or not 0<=recipe["filaments"]<=6:
        raise ValueError("orb filament count must be 0 to 6")
    if type(recipe["seed"]) is not int or not 0<=recipe["seed"]<2**32:
        raise ValueError("invalid orb seed")
    lx,ly=dl.pair(recipe["light"])
    if math.hypot(lx,ly)<.001:
        raise ValueError("orb light must be nonzero")
    return recipe


def make_layers(recipe):
    parameters(recipe)
    x,y=recipe["center"]
    r=recipe["radius"]
    prefix=recipe["prefix"]
    color=recipe["color"]
    rgb=dl.rgb(color)
    opacity=recipe["opacity"]
    core,glow=recipe["core"],recipe["glow"]
    lx,ly=recipe["light"]
    n=math.hypot(lx,ly)
    ux,uy=lx/n,ly/n
    rng=random.Random(recipe["seed"])
    body_id=prefix+"_body"
    layers=[]

    def ellipse(name,cx,cy,radius,fill,alpha,stops,gradient_center=None,gradient_radius=None,clip=False):
        layer={"id":prefix+"_"+name,"kind":"ellipse","group":prefix,
               "box":[round(cx-radius,6),round(cy-radius,6),round(2*radius,6),round(2*radius,6)],
               "fill":fill,"opacity":round(alpha,6),"visible":True,
               "gradient":{"center":gradient_center if gradient_center is not None else [cx,cy],
                           "radius":gradient_radius if gradient_radius is not None else radius,
                           "stops":stops}}
        if clip:
            layer["clips"]=[{"id":body_id,"mode":"intersect"}]
        return layer

    if glow:
        # A compact, optional halo. Never more than 1.5 times body radius.
        halo_r=round(r*(1+.5*glow),6)
        layers.append(ellipse("halo",x,y,halo_r,color,opacity*.38*glow,[
            {"offset":0,"color":color,"alpha":.85},
            {"offset":.55,"color":color,"alpha":.55},
            {"offset":1,"color":color,"alpha":0}]))
    lit=tone(rgb,True,.52)
    dark=tone(rgb,False,.55)
    light_center=[round(x+.26*r*ux,6),round(y+.26*r*uy,6)]
    layers.append(ellipse("body",x,y,r,color,opacity,[
        {"offset":0,"color":lit,"alpha":1},
        {"offset":.38,"color":tone(rgb,True,.22),"alpha":1},
        {"offset":.76,"color":color,"alpha":1},
        {"offset":1,"color":dark,"alpha":.88}],
        gradient_center=light_center,gradient_radius=round(1.26*r,6)))
    if core:
        cr=round(r*(.18+.36*core),6)
        cx=round(x+.15*r*ux,6)
        cy=round(y+.15*r*uy,6)
        hot=tone(rgb,True,.88)
        layers.append(ellipse("core",cx,cy,cr,hot,opacity*core,[
            {"offset":0,"color":hot,"alpha":1},
            {"offset":.35,"color":lit,"alpha":.78},
            {"offset":1,"color":color,"alpha":0}],clip=True))

    # Internal arcs remain inside the body; the clip also protects later edits.
    for i in range(recipe["filaments"]):
        angle=rng.uniform(0,math.tau)
        sweep=rng.uniform(.65,1.8)
        rr=r*rng.uniform(.56,.83)
        half=max(.12,r*.035)
        a,b=[],[]
        for j in range(17):
            t=j/16
            theta=angle+sweep*t
            h=half*(.15+.85*math.sin(math.pi*t))
            for seq,rad in ((a,rr+h),(b,rr-h)):
                seq.append([round(x+rad*math.cos(theta),6),round(y+rad*math.sin(theta),6)])
        ink=tone(rgb,True,.66)
        layers.append({"id":f"{prefix}_arc_{i:02d}","kind":"polygon","group":prefix,
                       "points":a+list(reversed(b)),"fill":ink,"visible":True,
                       "opacity":round(opacity*(.28+.37*core),6),
                       "clips":[{"id":body_id,"mode":"intersect"}]})
    return layers


def plan(scene,recipe):
    dl.validate(scene)
    layers=make_layers(recipe)
    dl.validate({**scene,"layers":[*scene["layers"],*layers]})
    return [{"op":"add","layer":layer} for layer in layers]
