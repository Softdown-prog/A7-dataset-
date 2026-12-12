"""Static annular sword-trail ribbon with a tapered tail and luminous core."""
import math

from . import drawing_lab as dl
from .drawing_material import tone

SCHEMA = "A7_DRAWING_SWORD_TRAIL_V1"
FIELDS = {"schema","prefix","path","width","color","opacity","fade","glow"}


def parameters(recipe):
    if not isinstance(recipe,dict) or set(recipe)!=FIELDS or recipe["schema"]!=SCHEMA:
        raise ValueError("invalid sword trail recipe")
    prefix=recipe["prefix"]
    if not isinstance(prefix,str) or not dl.ID.fullmatch(prefix) or len(prefix)>40:
        raise ValueError("invalid trail prefix")
    path=recipe["path"]
    if not isinstance(path,dict) or set(path)!={"center","radius","start_deg","sweep_deg"}:
        raise ValueError("invalid circular trail path")
    dl.pair(path["center"])
    radius=dl.number(path["radius"])
    if not 8<=radius<=256 or not -360<=dl.number(path["start_deg"])<=360:
        raise ValueError("invalid trail radius or start angle")
    if not 10<=abs(dl.number(path["sweep_deg"]))<=170:
        raise ValueError("trail sweep magnitude must be 10 to 170 degrees")
    a,b=dl.pair(recipe["width"])
    if not .5<=a<=min(64,radius) or not .5<=b<=min(64,radius):
        raise ValueError("invalid trail width")
    for key in ("opacity","fade","glow"):
        if not 0<=dl.number(recipe[key])<=1:
            raise ValueError("trail controls must be 0 to 1")
    dl.rgb(recipe["color"])
    return recipe


def make_layers(recipe):
    parameters(recipe)
    path=recipe["path"]
    cx,cy=path["center"]
    radius=path["radius"]
    start=math.radians(path["start_deg"])
    sweep=math.radians(path["sweep_deg"])
    tail,head=recipe["width"]
    prefix=recipe["prefix"]
    color=recipe["color"]
    rgb=dl.rgb(color)
    opacity=recipe["opacity"]
    fade=recipe["fade"]
    glow=recipe["glow"]

    def point(t,offset=0):
        a=start+sweep*t
        r=radius+offset
        return [round(cx+r*math.cos(a),6),round(cy+r*math.sin(a),6)]

    def ribbon(factor):
        outer,inner=[],[]
        for i in range(32):
            t=i/31
            blend=t*t*(3-2*t)
            half=(tail+(head-tail)*blend)*factor/2
            outer.append(point(t,half))
            inner.append(point(t,-half))
        return outer+list(reversed(inner))

    # The chord gradient is a portable approximation of along-arc fading.
    # On the centerline, progress is monotone for sweeps below 180 degrees.
    body_id=prefix+"_body"
    bright=tone(rgb,True,.35*glow)
    body={"id":body_id,"kind":"polygon","group":prefix,"points":ribbon(1),
          "fill":color,"opacity":opacity,"visible":True,
          "gradient":{"start":point(0),"end":point(1),"stops":[
              {"offset":0,"color":color,"alpha":1-fade},
              {"offset":.45,"color":color,"alpha":1-.55*fade},
              {"offset":1,"color":bright,"alpha":1}]}}
    layers=[body]
    if glow:
        ink=tone(rgb,True,.78)
        layers.append({"id":prefix+"_core","kind":"polygon","group":prefix,
                       "points":ribbon(.32),"fill":ink,"visible":True,
                       "opacity":round(opacity*glow*.8,6),
                       "clips":[{"id":body_id,"mode":"intersect"}],
                       "gradient":{"start":point(0),"end":point(1),"stops":[
                           {"offset":0,"color":ink,"alpha":1-fade},
                           {"offset":.5,"color":ink,"alpha":1-.45*fade},
                           {"offset":1,"color":ink,"alpha":1}]}})
    return layers


def plan(scene,recipe):
    dl.validate(scene)
    layers=make_layers(recipe)
    dl.validate({**scene,"layers":[*scene["layers"],*layers]})
    return [{"op":"add","layer":layer} for layer in layers]
