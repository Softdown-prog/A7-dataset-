"""Compare applied appearance with native default on identical geometry."""
import base64
from copy import deepcopy
from io import BytesIO

import numpy as np
from PIL import Image

from . import foundation_assembly as assembly
from . import foundation_extrusion_preview as projection
from . import foundation_geometry as foundation
from .canvas_geometry import fields, require
from .volume_engine.volumetric import mesh

CONTRACT="A7_FOUNDATION_APPEARANCE_COMPARISON_V1"


def capabilities():
    return {"contract":CONTRACT,"endpoint":"foundation-appearance-comparison",
            "baseline":"native_defaults_same_rgb_geometry_camera",
            "metricsDomain":"fully_opaque_pixels","alphaInvariant":True,
            "persistent":False}


def _pixels(atlas):
    with Image.open(BytesIO(base64.b64decode(atlas["base64"],validate=True))) as image:
        require(image.mode=="RGBA","invalid comparison atlas mode")
        return np.array(image,dtype=np.uint8)


def metrics(a,b):
    require(a.shape==b.shape and a.ndim==3 and a.shape[2]==4,"invalid comparison dimensions")
    require(np.array_equal(a[:,:,3],b[:,:,3]),"appearance changed alpha coverage")
    opaque=a[:,:,3]==255
    n=int(opaque.sum())
    if not n:
        return {"opaque_pixels":0,"changed_pixels":0,"changed_fraction":None,
                "mean_absolute_rgb_delta":None,"baseline_mean_luma":None,"applied_mean_luma":None}
    x=a[:,:,:3][opaque].astype(np.int16)
    y=b[:,:,:3][opaque].astype(np.int16)
    delta=np.abs(x-y)
    changed=int(np.any(delta!=0,axis=1).sum())
    weights=np.array([.2126,.7152,.0722])
    return {"opaque_pixels":n,"changed_pixels":changed,"changed_fraction":changed/n,
            "mean_absolute_rgb_delta":float(delta.mean()),
            "baseline_mean_luma":float((x@weights).mean()),
            "applied_mean_luma":float((y@weights).mean())}


def compare(data):
    fields(data,["source","size","supersample"])
    size,ss=data["size"],data["supersample"]
    projection.validate_resolution(size,ss)
    result=assembly.solve(data["source"])
    recipe=result["recipe"]
    baseline=deepcopy(recipe)
    baseline.pop("lighting",None)
    baseline.pop("materialProfiles",None)
    # Both projections use exactly the same triangle list, camera and base RGB.
    triangles=mesh(recipe)
    before=projection.render_atlas(baseline,triangles,size,ss)
    after=projection.render_atlas(recipe,triangles,size,ss)
    a,b=_pixels(before["atlas"]),_pixels(after["atlas"])
    require(a.shape==(2*size,2*size,4) and b.shape==a.shape,"invalid comparison atlas dimensions")
    overall=metrics(a,b)
    views=[]
    for left,right in zip(before["views"],after["views"]):
        require(left==right,"appearance changed view framing")
        x,y,w,h=left["rect"]
        views.append({"direction":left["direction"],**metrics(a[y:y+h,x:x+w],b[y:y+h,x:x+w])})
    candidate={"contract":assembly.PREVIEW,"request":data,"assembly":result,**after,
               "status":"review_required","art_approved":False,"training_approved":False,
               "runtime_promotion":False}
    return {"contract":CONTRACT,"baseline":{**before,
                "recipe_sha256":foundation.digest(foundation.canonical(baseline))},
            "applied":candidate,"metrics":{"alpha_equal":True,"domain":"fully_opaque_pixels",
                 "overall":overall,"views":views},
            "status":"review_required","art_approved":False,"training_approved":False,
            "runtime_promotion":False}
