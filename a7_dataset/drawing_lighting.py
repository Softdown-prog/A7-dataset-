"""Editable planar shadow silhouettes and clipped specular highlights."""
import copy
import math

from . import drawing_lab as dl, drawing_transform as tr

SHADOW_SCHEMA = "A7_PROJECTED_SHADOW_V1"
SPOT_SCHEMA = "A7_SPECULAR_SPOT_V1"


def parameters(kind,recipe):
    common={"schema","source","layer_id","color","opacity"}
    extra={"offset","receiver"} if kind=="projected_shadow" else {"center","radius"}
    expected=SHADOW_SCHEMA if kind=="projected_shadow" else SPOT_SCHEMA
    if kind not in ("projected_shadow","specular_spot") or not isinstance(recipe,dict) or set(recipe)!=common|extra or recipe["schema"]!=expected:
        raise ValueError("invalid lighting recipe")
    for key in ("source","layer_id"):
        tr._id(recipe[key])
    if recipe["source"]==recipe["layer_id"]:
        raise ValueError("lighting layer must have a distinct ID")
    dl.rgb(recipe["color"])
    if not 0<dl.number(recipe["opacity"])<=1:
        raise ValueError("lighting opacity must be greater than 0 and at most 1")
    if kind=="projected_shadow":
        dx,dy=dl.pair(recipe["offset"])
        if not 0.5<=math.hypot(dx,dy)<=128:
            raise ValueError("shadow offset outside 0.5 to 128 pixels")
        if recipe["receiver"] is not None:
            tr._id(recipe["receiver"])
            if recipe["receiver"] in (recipe["source"],recipe["layer_id"]):
                raise ValueError("receiver must be a separate layer")
    else:
        dl.pair(recipe["center"])
        if not 1<=dl.number(recipe["radius"])<=128:
            raise ValueError("spot radius outside 1 to 128 pixels")
    return recipe


def plan(scene,kind,recipe):
    parameters(kind,recipe)
    dl.validate(scene)
    layers=scene["layers"]
    by_id={l["id"]:i for i,l in enumerate(layers)}
    if recipe["source"] not in by_id or recipe["layer_id"] in by_id:
        raise ValueError("source missing or lighting ID already exists")
    i=by_id[recipe["source"]]
    source=layers[i]
    if not source["visible"] or source["opacity"]==0:
        raise ValueError("lighting source must be visible")
    base={"id":recipe["layer_id"],"fill":recipe["color"],"opacity":recipe["opacity"],"visible":True}
    if source.get("group") is not None:
        base["group"]=source["group"]
    if kind=="projected_shadow":
        if source.get("clips"):
            raise ValueError("clipped casters are not supported by silhouette projection")
        if source["opacity"]!=1 or any(s.get("alpha",1)!=1 for s in (source.get("gradient") or {}).get("stops",[])):
            raise ValueError("shadow caster must have opaque fill")
        # Copy only geometry; never copy stroke, gradient or source opacity.
        keys={"rect":("box",),"ellipse":("box",),"polygon":("points",),"bezier":("start","segments")}
        layer={**base,"kind":source["kind"],**{k:copy.deepcopy(source[k]) for k in keys[source["kind"]]}}
        single={**scene,"layers":[layer]}
        tr.apply(single,{"target":{"ids":[layer["id"]]},"pivot":[0,0],"translation":recipe["offset"],"rotation_deg":0,"scale":1})
        layer=single["layers"][0]
        receiver=recipe["receiver"]
        if receiver is not None:
            if receiver not in by_id or by_id[receiver]>=i or not layers[by_id[receiver]]["visible"]:
                raise ValueError("shadow receiver must be visible and below caster")
            if layers[by_id[receiver]].get("clips"):
                raise ValueError("clipped shadow receivers are not supported")
            layer["clips"]=[{"id":receiver,"mode":"intersect"}]
        target=i
    else:
        if source["opacity"]!=1 or any(s.get("alpha",1)!=1 for s in (source.get("gradient") or {}).get("stops",[])):
            raise ValueError("specular spot requires opaque source fill")
        clips=[{"id":source["id"],"mode":"intersect"},*copy.deepcopy(source.get("clips") or [])]
        if len(clips)>4:
            raise ValueError("source uses all four clip slots")
        x,y=recipe["center"]
        radius=recipe["radius"]
        layer={**base,"kind":"ellipse","box":[x-radius,y-radius,2*radius,2*radius],
               "gradient":{"center":[x,y],"radius":radius,"stops":[
                   {"offset":0,"color":recipe["color"],"alpha":1},
                   {"offset":0.45,"color":recipe["color"],"alpha":0.55},
                   {"offset":1,"color":recipe["color"],"alpha":0}]},
               "clips":clips}
        target=i+1
    final=list(layers)
    final.insert(target,layer)
    dl.validate({**scene,"layers":final})
    return [{"op":"add","layer":layer},{"op":"move","id":layer["id"],"index":target}]
