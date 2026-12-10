"""Read-only visual and geometric diagnostics of V1 directional proposals."""
import base64
import math
from collections import Counter
import numpy as np

from . import directional_projection as projection
from .anatomy import FAMILIES,generate_recipe,_pixel
from .batch import digest,json_bytes
from .maps import encode
from .render import fields

SCHEMA="A7_DIRECTIONAL_REVIEW_V1"

def visibility(body,direction):
    """Measure existing fixed-order occlusion; never change geometry or alpha."""
    parts=[projection.projected_primitive(*p,direction) for p in projection.world_parts(body)]
    masks={}
    errors={}
    n=body["size"]
    labels=np.zeros((n,n),dtype=np.uint8)
    for i,p in enumerate(parts,1):
        role=p["id"]
        try:
            mask=fields(p["primitive"])[1]
            masks[role]=mask
            labels[mask]=i
        except (ValueError,FloatingPointError) as exc:
            errors[role]=str(exc)
    rows={}
    for i,p in enumerate(parts,1):
        role,parent=p["id"],p["parent"]
        if role not in masks:
            rows[role]={"error":errors[role]}
            continue
        mask=masks[role]
        total=int(mask.sum())
        visible=int((labels==i).sum())
        entry={"support_pixels":total,"visible_pixels":visible,
               "visibility_fraction":visible/total if total else 0.,
               "clipped":bool(mask[[0,-1],:].any() or mask[:,[0,-1]].any()),
               "contact_pixels":None,"anchor_error_px":None}
        if parent in masks:
            ys,xs=np.nonzero(mask&masks[parent])
            entry["contact_pixels"]=int(len(xs))
            if len(xs):
                x,y=_pixel(p["anchor"],n)
                entry["anchor_error_px"]=float(math.sqrt(int(((xs-x)**2+(ys-y)**2).min())))
        rows[role]=entry
    return {"parts":rows,
            "fully_occluded":[k for k,v in rows.items() if v.get("visible_pixels")==0],
            "clipped":[k for k,v in rows.items() if v.get("clipped")],
            "disconnected":[k for k,v in rows.items() if v.get("contact_pixels")==0],
            "contact_outside_tolerance":[k for k,v in rows.items()
                                         if v.get("anchor_error_px") is not None and v["anchor_error_px"]>3],
            "errors":errors,"composition":"legacy_fixed_order"}

def image_payload(array):
    raw=encode(array)
    return {"sha256":digest(raw),"png_base64":base64.b64encode(raw).decode("ascii")}

def review(family,seed,size,include_images=True):
    if (family not in FAMILIES or type(seed) is not int or type(size) is not int
            or not 64<=size<=256 or type(include_images) is not bool):
        raise ValueError("invalid directional review request")
    # Replay exactly the same seed; no alternative sampling.
    body=generate_recipe(family,seed,size)
    images={}
    report,job,sheet=projection.propose(family,seed,size,review_images=images)
    if report["source_recipe_sha256"]!=digest(json_bytes(body)):
        raise ValueError("source identity mismatch")
    views={}
    for d in projection.DIRECTIONS:
        entry={"result":report["views"][d],"geometry":visibility(body,d)}
        if include_images and d in images:
            if digest(images[d].tobytes())!=entry["result"]["rgba_sha256"]:
                raise ValueError("diagnostic image identity mismatch")
            entry["image"]=image_payload(images[d])
        views[d]=entry
    result={"schema":SCHEMA,"proposal":report,"views":views,"job":job,
            "local_review_only":True,"art_approved":False,"training_approved":False,
            "asset_forge_validated":False}
    if include_images and sheet is not None:
        result["sheet"]=image_payload(sheet)
    return result

def benchmark(count,seed,size=96):
    """Evaluate scheduled original candidates without approving or training."""
    if type(count) is not int or count<1 or type(seed) is not int or type(size) is not int or not 64<=size<=256:
        raise ValueError("invalid benchmark configuration")
    directions={d:Counter() for d in projection.DIRECTIONS}
    families={f:Counter() for f in FAMILIES}
    occlusion={d:Counter() for d in projection.DIRECTIONS}
    failures=Counter()
    rows=[]
    for i in range(count):
        family=tuple(FAMILIES)[i%len(FAMILIES)]
        local=int(digest(json_bytes([projection.SCHEMA,seed,i,family]))[:16],16)
        families[family]["attempted"]+=1
        try:
            r=review(family,local,size,include_images=False)
        except ValueError as exc:
            families[family]["rejected"]+=1
            failures[str(exc)]+=1
            rows.append({"index":i,"family":family,"seed":local,"status":"rejected","reason":str(exc)})
            for d in directions:
                directions[d]["unavailable"]+=1
            continue
        proposal=r["proposal"]
        families[family]["accepted" if r["job"] is not None else "rejected"]+=1
        if proposal["reason"]:
            failures[proposal["reason"]]+=1
        for d,v in r["views"].items():
            directions[d][v["result"]["status"]]+=1
            if v["result"]["reason"]:
                failures[d+": "+v["result"]["reason"]]+=1
            occlusion[d].update(v["geometry"]["fully_occluded"])
        rows.append({"index":i,"family":family,"seed":local,"proposal":proposal,
                     "geometry":{d:v["geometry"] for d,v in r["views"].items()}})
    accepted=sum(v["accepted"] for v in families.values())
    return {"schema":SCHEMA,"count":count,"seed":seed,"size":size,"accepted":accepted,
            "rejected":count-accepted,"coverage":accepted/count,
            "families":{k:dict(v) for k,v in families.items()},
            "directions":{k:dict(v) for k,v in directions.items()},
            "fully_occluded_by_direction":{k:dict(v) for k,v in occlusion.items()},
            "failures":dict(failures),"records":rows,
            "art_approved":False,"training_approved":False}
