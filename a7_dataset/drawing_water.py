"""Editable static water surface: bounded silhouette and seeded wave bands."""
import math
import random

from . import drawing_lab as dl
from .drawing_material import tone

SCHEMA = "A7_DRAWING_WATER_V1"
FIELDS = {"schema","prefix","center","size","flow","color","seed",
          "ripples","amplitude","reflection","translucency"}


def parameters(recipe):
    if not isinstance(recipe,dict) or set(recipe)!=FIELDS or recipe["schema"]!=SCHEMA:
        raise ValueError("invalid water recipe")
    prefix=recipe["prefix"]
    if not isinstance(prefix,str) or not dl.ID.fullmatch(prefix) or len(prefix)>40:
        raise ValueError("invalid water prefix")
    dl.pair(recipe["center"])
    w,h=dl.pair(recipe["size"])
    if not 12<=w<=384 or not 8<=h<=256:
        raise ValueError("invalid water dimensions")
    fx,fy=dl.pair(recipe["flow"])
    if math.hypot(fx,fy)<.001:
        raise ValueError("water flow direction must be nonzero")
    dl.rgb(recipe["color"])
    if type(recipe["seed"]) is not int or not 0<=recipe["seed"]<2**32:
        raise ValueError("invalid water seed")
    if type(recipe["ripples"]) is not int or not 0<=recipe["ripples"]<=12:
        raise ValueError("water ripples must be 0 to 12")
    for key in ("amplitude","reflection","translucency"):
        if not 0<=dl.number(recipe[key])<=1:
            raise ValueError("water controls must be 0 to 1")
    return recipe


def make_layers(recipe, *, wave_phase=0):
    parameters(recipe)
    if type(wave_phase) not in (int,float) or not math.isfinite(wave_phase) or not 0<=wave_phase<=math.tau:
        raise ValueError("invalid wave phase")
    wave_phase=wave_phase%math.tau
    cx,cy=recipe["center"]
    rx,ry=(v/2 for v in recipe["size"])
    fx,fy=recipe["flow"]
    norm=math.hypot(fx,fy)
    ux,uy=fx/norm,fy/norm
    prefix=recipe["prefix"]
    color=recipe["color"]
    rgb=dl.rgb(color)
    trans=recipe["translucency"]
    reflect=recipe["reflection"]
    rng=random.Random(recipe["seed"])

    def point(u,v):
        return [round(cx+ux*rx*u-uy*ry*v,6),
                round(cy+uy*rx*u+ux*ry*v,6)]

    # A rotated ellipse, with a single alpha layer under the waves.
    body_id=prefix+"_body"
    layers=[{"id":body_id,"kind":"polygon","group":prefix,
             "points":[point(math.cos(i*math.tau/64),math.sin(i*math.tau/64)) for i in range(64)],
             "fill":color,"visible":True,"opacity":round(1-.65*trans,6),
             "gradient":{"start":point(0,-1),"end":point(0,1),"stops":[
                 {"offset":0,"color":tone(rgb,True,.35),"alpha":1-.55*trans},
                 {"offset":.25,"color":tone(rgb,True,.12),"alpha":1-.08*trans},
                 {"offset":.55,"color":color,"alpha":1},
                 {"offset":.82,"color":tone(rgb,False,.25),"alpha":1-.08*trans},
                 {"offset":1,"color":tone(rgb,False,.12),"alpha":1-.55*trans}]}}]
    count=recipe["ripples"]
    if not count:
        return layers
    spacing=1.56/(count+1)
    for i in range(count):
        u=-.78+spacing*(i+1)
        phase=rng.uniform(0,math.tau)+wave_phase
        half_span=.79*math.sqrt(1-u*u)*rng.uniform(.82,1)
        bend=min(.13,spacing*.28)*recipe["amplitude"]
        thickness=min(.045,spacing*.13)
        # Bands cross the flow; sinusoidal displacement is bounded by spacing.
        # A tapered pair of edges shares a single polygon rather than strokes.
        upper=[]
        lower=[]
        for j in range(17):
            t=j/16
            v=half_span*(2*t-1)
            wave=u+bend*math.sin(math.tau*t+phase)
            half=thickness*(.15+.85*math.sin(math.pi*t))
            upper.append(point(wave-half,v))
            lower.append(point(wave+half,v))
        ink=tone(rgb,True,.10+.75*reflect)
        layers.append({"id":f"{prefix}_wave_{i:02d}","kind":"polygon","group":prefix,
                       "points":upper+list(reversed(lower)),"fill":ink,"visible":True,
                       "opacity":round((.14+.46*reflect)*(1-.45*trans),6),
                       "clips":[{"id":body_id,"mode":"intersect"}],
                       "gradient":{"start":point(u,-half_span),"end":point(u,half_span),
                                   "stops":[{"offset":0,"color":ink,"alpha":0},
                                            {"offset":.2,"color":ink,"alpha":.7},
                                            {"offset":.5,"color":ink,"alpha":1},
                                            {"offset":.8,"color":ink,"alpha":.7},
                                            {"offset":1,"color":ink,"alpha":0}]}})
    return layers


def plan(scene,recipe):
    dl.validate(scene)
    layers=make_layers(recipe)
    dl.validate({**scene,"layers":[*scene["layers"],*layers]})
    # Insert the body first so all following masks reference existing IDs.
    return [{"op":"add","layer":layer} for layer in layers]
