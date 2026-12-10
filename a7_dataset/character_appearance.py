"""Original frontal outfit supervision compatible with Asset Forge V5.1.

Restricted pilot: color/material wardrobe patches and zero or one one-piece
hand-held item. No cloth simulation, silhouette clothing or new topology.
"""
from copy import deepcopy
import math
import random
import numpy as np
from .anatomy import assemble, generate_recipe, condition
from .anatomy_rig import extract_rig, forward_kinematics, rotate, wrap
from .materials import apply_material
from .commands import validate_primitive
from .render import fields,render

APPEARANCE="A7_ANATOMY_APPEARANCE_V1"
OUTFIT="A7_CHARACTER_OUTFIT_V1"
STYLES=("traveler","guard","mage")
STYLE_FIELDS={"formula","color","ambient","specular","material"}

def appearance(recipe):
    assemble(recipe)
    return {"schema":APPEARANCE,"light":deepcopy(recipe["light"]),
            "parts":{p["id"]:{k:deepcopy(v) for k,v in p["primitive"].items()
                              if k in STYLE_FIELDS} for p in recipe["parts"]}}

def make_sample(family,style,seed,size):
    if style not in STYLES or type(seed) is not int:
        raise ValueError("invalid outfit condition")
    rng=random.Random(seed)
    body=generate_recipe(family,rng.getrandbits(64),size)
    rig=extract_rig(body)
    base=appearance(body)
    palettes={"traveler":((82,121,82),"fabric"),"guard":((127,139,151),"metal"),
              "mage":((96,66,151),"fabric")}
    rgb,material=palettes[style]
    color=[max(0,min(255,v+rng.randint(-15,15))) for v in rgb]
    wardrobe={}
    for role in ("torso","left_upper_arm","right_upper_arm"):
        p=apply_material(deepcopy(next(p["primitive"] for p in body["parts"] if p["id"]==role)),
                         material,rng.getrandbits(64))
        wardrobe[role]={"color":color[:],"material":p["material"],
                        "specular":.24 if style=="guard" else .08}
    equipment=[]
    if style!="traveler":
        hand="right_hand"
        # Exact center of the hand in its own bone coordinates. The item
        # contact is not searched or adjusted after rendering.
        bone=next(b for b in rig["bones"] if b["id"]==hand)
        contact=bone["center_offset"][:]
        piece={"formula":"capsule" if style=="mage" else "ellipsoid",
               "center":contact[:],"radii":[.035,.14] if style=="mage" else [.085,.10],
               "depth":.075,"angle":0.,"color":[126,83,48] if style=="mage" else [171,181,192],
               "ambient":.34,"specular":.12}
        equipment=[{"id":"staff" if style=="mage" else "buckler","bone":hand,
                    "layer":"front","contact":contact,"minVisible":.1,"pieces":[piece]}]
    outfit={"schema":OUTFIT,"wardrobe":wardrobe,"equipment":equipment}
    return body,rig,base,outfit

def render_sample(body,rig,base,outfit):
    if base!=appearance(body) or rig!=extract_rig(body):
        raise ValueError("body identity mismatch")
    if outfit.get("schema")!=OUTFIT or set(outfit)!={"schema","wardrobe","equipment"}:
        raise ValueError("invalid outfit")
    dressed=deepcopy(body)
    for part in dressed["parts"]:
        for k,v in outfit["wardrobe"].get(part["id"],{}).items():
            if k not in ("color","ambient","specular","material"):
                raise ValueError("wardrobe changes geometry")
            if k=="material" and v is None:
                part["primitive"].pop(k,None)
            else:
                part["primitive"][k]=deepcopy(v)
    if not set(outfit["wardrobe"])<=set(base["parts"]):
        raise ValueError("unknown wardrobe part")
    _,before,_,before_labels,_=assemble(body)
    _,after,_,labels,rgba=assemble(dressed,shaded=True)
    if not np.array_equal(before,after) or not np.array_equal(before_labels,labels):
        raise ValueError("wardrobe changed silhouette or visible parts")
    if extract_rig(dressed)!=rig:
        raise ValueError("wardrobe changed rig")
    frames=forward_kinematics(rig)
    n=body["size"]
    equipment_mask=np.zeros((n,n),dtype=bool)
    items=outfit["equipment"]
    if not isinstance(items,list) or len(items)>1:
        raise ValueError("pilot accepts zero or one equipment item")
    for item in items:
        if (set(item)!={"id","bone","layer","contact","minVisible","pieces"}
                or item["bone"]!="right_hand" or item["layer"]!="front"
                or len(item["pieces"])!=1 or item["minVisible"]!=.1):
            raise ValueError("unsupported equipment pilot contract")
        frame=frames[item["bone"]]
        def point(local):
            return [a+b for a,b in zip(frame["pivot"],rotate(local,frame["angle"]))]
        piece=item["pieces"][0]
        p={k:deepcopy(v) for k,v in piece.items() if k not in ("center","radii","angle")}
        p.update(size=n,light=deepcopy(body["light"]),center=point(piece["center"]),
                 rx=piece["radii"][0],ry=piece["radii"][1],angle=wrap(piece["angle"]+frame["angle"]))
        validate_primitive({k:v for k,v in p.items() if k!="center"})
        if any(abs(v)>=1 for v in p["center"]):
            raise ValueError("equipment center outside canvas")
        _,image=render(p)
        mask=image[:,:,3]==255
        if not mask.any() or mask[[0,-1],:].any() or mask[:,[0,-1]].any():
            raise ValueError("empty or clipped equipment")
        bone_mask=fields(next(q["primitive"] for q in dressed["parts"] if q["id"]==item["bone"]))[1]
        x,y=[round((v+1)*n/2-.5) for v in point(item["contact"])]
        if not (0<=x<n and 0<=y<n and mask[y,x] and bone_mask[y,x]):
            raise ValueError("equipment contact outside shared mask")
        # Exactly one front layer; it is entirely visible by construction.
        rgba[mask]=image[mask]
        equipment_mask|=mask
    return rgba,after,labels,equipment_mask,dressed
