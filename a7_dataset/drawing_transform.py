"""Atomic similarity transforms over named groups or explicit layer IDs."""
import copy
import math
from . import drawing_lab as dl

KAPPA=4*(math.sqrt(2)-1)/3

def _id(value):
    if not isinstance(value,str) or not dl.ID.fullmatch(value):
        raise ValueError("invalid layer or group id")
    return value

def selected(scene,target):
    if not isinstance(target,dict):
        raise ValueError("invalid transform target")
    if set(target)=={"group"}:
        group=_id(target["group"])
        ids=[l["id"] for l in scene["layers"] if l.get("group")==group]
    elif set(target)=={"ids"}:
        ids=target["ids"]
        if not isinstance(ids,list) or not 1<=len(ids)<=dl.MAX_LAYERS:
            raise ValueError("invalid layer selection")
        ids=[_id(i) for i in ids]
        if len(ids)!=len(set(ids)):
            raise ValueError("duplicate selected layer")
    else:
        raise ValueError("expected group or explicit layer ids")
    if not ids or not set(ids)<={l["id"] for l in scene["layers"]}:
        raise ValueError("transform target not found")
    return set(ids)

def apply(scene,op):
    dl.validate(scene)
    ids=selected(scene,op["target"])
    px,py=dl.pair(op["pivot"])
    tx,ty=dl.pair(op["translation"])
    angle=dl.number(op["rotation_deg"])
    scale=dl.number(op["scale"])
    if not 0.05<=scale<=20:
        raise ValueError("uniform scale outside 0.05 to 20")
    radians=math.radians(angle%360)
    c,s=math.cos(radians),math.sin(radians)
    def point(p):
        x,y=p[0]-px,p[1]-py
        return [round(px+tx+scale*(c*x-s*y),9),round(py+ty+scale*(s*x+c*y),9)]
    def transformed(layer):
        l=copy.deepcopy(layer)
        kind=l["kind"]
        if kind in ("rect","ellipse"):
            x,y,w,h=l["box"]
            if angle%360==0:
                l["box"]=[*point([x,y]),round(w*scale,9),round(h*scale,9)]
            elif kind=="rect":
                l.pop("box")
                l["kind"]="polygon"
                l["points"]=[point(v) for v in dl.outline(layer)]
            else:
                l.pop("box")
                l["kind"]="bezier"
                cx,cy=x+w/2,y+h/2
                a,b=w/2,h/2
                k=KAPPA
                l["start"]=point([cx+a,cy])
                curves=[
                    [cx+a,cy+k*b,cx+k*a,cy+b,cx,cy+b],
                    [cx-k*a,cy+b,cx-a,cy+k*b,cx-a,cy],
                    [cx-a,cy-k*b,cx-k*a,cy-b,cx,cy-b],
                    [cx+k*a,cy-b,cx+a,cy-k*b,cx+a,cy],
                ]
                l["segments"]=[point(v[:2])+point(v[2:4])+point(v[4:]) for v in curves]
        elif kind=="polygon":
            l["points"]=[point(p) for p in l["points"]]
        else:
            l["start"]=point(l["start"])
            l["segments"]=[point(v[:2])+point(v[2:4])+point(v[4:]) for v in l["segments"]]
        if l.get("gradient") is not None:
            if "center" in l["gradient"]:
                l["gradient"]["center"]=point(l["gradient"]["center"])
                l["gradient"]["radius"]=round(l["gradient"]["radius"]*scale,9)
            else:
                for key in ("start","end"):
                    l["gradient"][key]=point(l["gradient"][key])
        if l.get("stroke") is not None:
            l["stroke"]["width"]=round(l["stroke"]["width"]*scale,9)
        return l
    layers=[transformed(l) if l["id"] in ids else l for l in scene["layers"]]
    dl.validate({**scene,"layers":layers})
    scene["layers"]=layers
