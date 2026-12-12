"""Seeded static smoke plume with soft radial alpha and bounded lateral drift."""
import math
import random

from . import drawing_lab as dl
from .drawing_material import tone

SCHEMA = "A7_DRAWING_SMOKE_V1"
FIELDS = {"schema","prefix","origin","drift","length","radius","spread",
          "density","turbulence","dissipation","color","seed","puffs"}


def parameters(recipe):
    if not isinstance(recipe,dict) or set(recipe)!=FIELDS or recipe["schema"]!=SCHEMA:
        raise ValueError("invalid smoke recipe")
    prefix=recipe["prefix"]
    if not isinstance(prefix,str) or not dl.ID.fullmatch(prefix) or len(prefix)>40:
        raise ValueError("invalid smoke prefix")
    dl.pair(recipe["origin"])
    dx,dy=dl.pair(recipe["drift"])
    if math.hypot(dx,dy)<.001:
        raise ValueError("smoke drift must be nonzero")
    length=dl.number(recipe["length"])
    radius=dl.number(recipe["radius"])
    if not 8<=length<=256 or not 3<=radius<=64:
        raise ValueError("invalid smoke length or radius")
    if type(recipe["puffs"]) is not int or not 4<=recipe["puffs"]<=16:
        raise ValueError("smoke puff count must be 4 to 16")
    # Keep successive centers close enough to form a plume at zero turbulence.
    if length/(recipe["puffs"]-1)>radius:
        raise ValueError("smoke spacing exceeds initial radius; increase puffs or radius")
    for key in ("spread","density","turbulence","dissipation"):
        if not 0<=dl.number(recipe[key])<=1:
            raise ValueError("smoke controls must be 0 to 1")
    dl.rgb(recipe["color"])
    if type(recipe["seed"]) is not int or not 0<=recipe["seed"]<2**32:
        raise ValueError("invalid smoke seed")
    return recipe


def make_layers(recipe):
    parameters(recipe)
    x,y=recipe["origin"]
    dx,dy=recipe["drift"]
    norm=math.hypot(dx,dy)
    ux,uy=dx/norm,dy/norm
    rng=random.Random(recipe["seed"])
    phase=rng.uniform(0,math.tau)
    turns=rng.uniform(1,2)
    prefix=recipe["prefix"]
    rgb=dl.rgb(recipe["color"])
    layers=[]
    for i in range(recipe["puffs"]):
        t=i/(recipe["puffs"]-1)
        # Smooth, seeded meander grows downstream; no time integration.
        offset=recipe["turbulence"]*recipe["radius"]*.85*t*math.sin(phase+turns*math.tau*t)
        cx=round(x+ux*recipe["length"]*t-uy*offset,6)
        cy=round(y+uy*recipe["length"]*t+ux*offset,6)
        r=round(recipe["radius"]*(1+recipe["spread"]*t),6)
        opacity=round(recipe["density"]*.78*(1-recipe["dissipation"]*t)**1.5,6)
        shade=round(.18*t,6)
        color=tone(rgb,True,shade)
        layers.append({"id":f"{prefix}_puff_{i:02d}","kind":"ellipse","group":prefix,
                       "box":[round(cx-r,6),round(cy-r,6),2*r,2*r],
                       "fill":color,"visible":True,"opacity":opacity,
                       "gradient":{"center":[cx,cy],"radius":r,"stops":[
                           {"offset":0,"color":color,"alpha":1},
                           {"offset":.28,"color":color,"alpha":.84},
                           {"offset":.58,"color":color,"alpha":.42},
                           {"offset":.82,"color":color,"alpha":.10},
                           {"offset":1,"color":color,"alpha":0}]}})
    # Draw distant puffs first; preserve editable near-origin details on top.
    return list(reversed(layers))


def plan(scene,recipe):
    dl.validate(scene)
    layers=make_layers(recipe)
    dl.validate({**scene,"layers":[*scene["layers"],*layers]})
    return [{"op":"add","layer":layer} for layer in layers]
