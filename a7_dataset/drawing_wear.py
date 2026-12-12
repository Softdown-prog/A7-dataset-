"""Deterministic, non-destructive wear accents on an existing opaque surface."""
import copy
import math
import random

from . import drawing_lab as dl
from .drawing_material import tone

SCHEMA = "A7_DRAWING_WEAR_V1"
PATTERNS = ("crack", "scratch", "stain", "edge_wear")
FIELDS = {"schema","source","above","prefix","pattern","seed","count","strength","size","angle_deg"}


def parameters(recipe):
    if not isinstance(recipe,dict) or set(recipe)!=FIELDS or recipe["schema"]!=SCHEMA:
        raise ValueError("invalid wear recipe")
    for k in ("source","prefix","above"):
        if k=="above" and recipe[k] is None:
            continue
        if not isinstance(recipe[k],str) or not dl.ID.fullmatch(recipe[k]):
            raise ValueError("invalid wear layer ID")
    if len(recipe["prefix"])>45:
        raise ValueError("wear prefix too long")
    if recipe["pattern"] not in PATTERNS:
        raise ValueError("unknown wear pattern")
    if type(recipe["seed"]) is not int or not 0<=recipe["seed"]<2**32:
        raise ValueError("invalid wear seed")
    if type(recipe["count"]) is not int or not 1<=recipe["count"]<=24:
        raise ValueError("wear count must be 1 to 24")
    if not 0<dl.number(recipe["strength"])<=1 or not 1<=dl.number(recipe["size"])<=64:
        raise ValueError("invalid wear strength or size")
    if not -360<=dl.number(recipe["angle_deg"])<=360:
        raise ValueError("invalid wear angle")
    return recipe


def _ribbon(center, angle, size, rng, jagged):
    c,s=math.cos(angle),math.sin(angle)
    n=7 if jagged else 3
    half=max(.18,min(1.5,size*(.035 if jagged else .018)))
    spine=[]
    for i in range(n):
        t=i/(n-1)
        x=(t-.5)*size
        y=rng.uniform(-.14,.14)*size if jagged and 0<i<n-1 else 0
        width=half*(.25+.75*math.sin(math.pi*t))
        spine.append((x,y,width))
    local=[(x,y-width) for x,y,width in spine]+[(x,y+width) for x,y,width in reversed(spine)]
    return [[round(center[0]+c*x-s*y,6),round(center[1]+s*x+c*y,6)] for x,y in local]


def _boundary(outline):
    edges=[]
    total=0
    for a,b in zip(outline,outline[1:]+outline[:1]):
        length=math.dist(a,b)
        if length>1e-6:
            total+=length
            edges.append((total,length,a,b))
    if total<1:
        raise ValueError("wear source has degenerate boundary")
    return total,edges


def _edge_mark(boundary,size,rng):
    total,edges=boundary
    distance=rng.random()*total
    end,length,a,b=next(e for e in edges if distance<e[0])
    t=(distance-(end-length))/length
    center=[a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t]
    angle=math.atan2(b[1]-a[1],b[0]-a[0])
    # Straddle the edge; source clipping keeps only the interior half.
    return _ribbon(center,angle,size,rng,False)


def plan(scene,recipe):
    parameters(recipe)
    dl.validate(scene)
    layers=scene["layers"]
    indices={l["id"]:i for i,l in enumerate(layers)}
    if recipe["source"] not in indices:
        raise ValueError("wear source not found")
    i=indices[recipe["source"]]
    source=layers[i]
    if not source["visible"] or source["opacity"]!=1 or any(
        s.get("alpha",1)!=1 for s in (source.get("gradient") or {}).get("stops",[])
    ):
        raise ValueError("wear source must have visible opaque fill")
    clips=[{"id":source["id"],"mode":"intersect"},*copy.deepcopy(source.get("clips") or [])]
    if len(clips)>4:
        raise ValueError("wear source uses all four clip slots")
    anchor=i
    if recipe["above"] is not None:
        anchor=indices.get(recipe["above"],-1)
        if anchor<i or (anchor!=i and {"id":source["id"],"mode":"intersect"} not in (layers[anchor].get("clips") or [])):
            raise ValueError("wear anchor must be the source or an overlay clipped to it")
    count=recipe["count"]
    if len(layers)+count>dl.MAX_LAYERS:
        raise ValueError("wear exceeds layer budget")
    outline=dl.outline(source)
    x0=max(0,min(p[0] for p in outline))
    y0=max(0,min(p[1] for p in outline))
    x1=min(scene["width"],max(p[0] for p in outline))
    y1=min(scene["height"],max(p[1] for p in outline))
    if min(x1-x0,y1-y0)<4:
        raise ValueError("wear source has insufficient visible bounds")
    rng=random.Random(recipe["seed"])
    pattern=recipe["pattern"]
    boundary=_boundary(outline) if pattern=="edge_wear" else None
    rgb=dl.rgb(source["fill"])
    generated=[]
    for n in range(count):
        center=[rng.uniform(x0,x1),rng.uniform(y0,y1)]
        size=recipe["size"]*rng.uniform(.65,1)
        angle=math.radians(recipe["angle_deg"]+rng.uniform(-20,20))
        color=tone(rgb,pattern in ("scratch","edge_wear"),.55 if pattern=="crack" else .35)
        layer={"id":f'{recipe["prefix"]}_{n:02d}',"kind":"polygon","fill":color,
               "opacity":round(recipe["strength"]*rng.uniform(.65,1),6),"visible":True,
               "clips":copy.deepcopy(clips)}
        if source.get("group") is not None:
            layer["group"]=source["group"]
        if pattern=="stain":
            x,y=center
            radius=size/2
            layer.update(kind="ellipse",box=[x-radius,y-radius,size,size],
                         gradient={"center":center,"radius":radius,"stops":[
                             {"offset":0,"color":color,"alpha":.85},
                             {"offset":.5,"color":color,"alpha":.45},
                             {"offset":1,"color":color,"alpha":0}]})
        elif pattern=="edge_wear":
            layer["points"]=_edge_mark(boundary,size,rng)
        else:
            layer["points"]=_ribbon(center,angle,size,rng,pattern=="crack")
        generated.append(layer)
    dl.validate({**scene,"layers":layers[:anchor+1]+generated+layers[anchor+1:]})
    ops=[]
    for n,layer in enumerate(generated):
        ops.extend([{"op":"add","layer":layer},{"op":"move","id":layer["id"],"index":anchor+1+n}])
    return ops
