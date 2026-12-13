"""Opt-in review composition of opaque surfaces and Drawing Lab effects.

No synthetic depth, normals, emission or ownership for translucent pixels.
"""
import base64
from io import BytesIO

import numpy as np
from PIL import Image

from .. import drawing_lab
from ..batch import digest, json_bytes
from ..maps import encode
from . import scene, surface_passes, surface_lighting, surface_integrity

SCHEMA = "A7_GRAPHICS_EFFECT_COMPOSITION_V1"
RESULT = "A7_GRAPHICS_EFFECT_COMPOSITION_PREVIEW_V1"
SURFACES = (surface_passes.SCHEMA, surface_passes.RELIEF_SCHEMA, surface_passes.TEXTURE_SCHEMA)
FLAGS = {"status":"review_required","art_approved":False,
         "training_approved":False,"runtime_promotion":False}


def capabilities():
    return {"schema":SCHEMA,"resultSchema":RESULT,
            "endpoint":"/api/v1/graphics-effect-composition-preview",
            "exampleEndpoint":"/api/v1/graphics-effect-composition-example",
            "available":surface_passes.capabilities()["available"],
            "surfaceSchemas":[*SURFACES,surface_lighting.SCHEMA],
            "effectSchema":drawing_lab.SCHEMA,"sizeRange":[32,512],
            "composition":"source_over_srgb8","placement":["front","behind"],
            "effectGeometryMaps":False,"persistent":False,"training":False}


def validate(request):
    scene.fields(request,("schema","base","effects","placement"))
    scene.require(request["schema"]==SCHEMA,"invalid effect composition schema")
    scene.require(request["placement"] in ("front","behind"),"invalid effect placement")
    base=request["base"]
    scene.require(isinstance(base,dict),"invalid base recipe")
    if base.get("schema")==surface_lighting.SCHEMA:
        surface_lighting.validate(base)
        surface=base["surface"]
    else:
        scene.require(base.get("schema") in SURFACES,"unsupported base schema")
        surface=surface_passes.validate(base)
    size=surface["scene"]["size"]
    scene.require(32<=size<=512,"effect composition requires 32..512 px")
    effects=drawing_lab.validate(request["effects"])
    scene.require(effects["width"]==size and effects["height"]==size,
                  "effect canvas must match base exactly; no resize")
    return request


def compose(base, effect, placement):
    """Native RGBA8 source-over; separate alpha maps, no mutation of inputs."""
    scene.require(placement in ("front","behind"),"invalid effect placement")
    scene.require(isinstance(base,np.ndarray) and isinstance(effect,np.ndarray)
                  and base.dtype==effect.dtype==np.uint8
                  and base.ndim==3 and base.shape==effect.shape and base.shape[2]==4
                  and base.shape[0]==base.shape[1] and 32<=base.shape[0]<=512,
                  "expected matching native RGBA8 canvases")
    with Image.fromarray(base) as a, Image.fromarray(effect) as b:
        with Image.alpha_composite(a,b) if placement=="front" else Image.alpha_composite(b,a) as result:
            pixels=np.array(result)
    return pixels


def _receipt(key,raw,fmt):
    return {"path":key+".png","format":fmt,"color_space":"srgb" if fmt=="RGBA8" else "linear",
            "bytes":len(raw),"sha256":digest(raw)}


def _read_effect(result, effects, size):
    scene.require(result["schema"]=="A7_DRAWING_LAB_PREVIEW_V1"
                  and result["scene_sha256"]==digest(json_bytes(effects))
                  and result["scene"]==effects and result["status"]=="review_required"
                  and result["art_approved"] is False and result["training_approved"] is False,
                  "invalid Drawing Lab receipt")
    raw=base64.b64decode(result["image"]["png_base64"],validate=True)
    scene.require(digest(raw)==result["image"]["sha256"],"effect hash mismatch")
    receipt=_receipt("effects",raw,"RGBA8")
    pixels=surface_integrity.read(raw,receipt,"effects",size,surface_integrity.FORMATS["beauty"])
    return raw,pixels


def render_base(base):
    """Shared base renderer and native receipt checks for V1 and V2."""
    lit=base["schema"]==surface_lighting.SCHEMA
    if lit:
        report,base_raw,maps=surface_lighting.build(base)
        manifest=report["surface_manifest"]
        surface_integrity.validate(manifest,maps,lit=base_raw,lit_receipt=report["image"])
        receipt=report["image"]
        key="lit"
    else:
        manifest,maps=surface_passes.build(base)
        surface_integrity.validate(manifest,maps)
        report=manifest
        base_raw=maps["beauty"]
        receipt=manifest["channels"]["beauty"]
        key="beauty"
    size=manifest["size"][0]
    scene.require(report["recipe_sha256"]==digest(json_bytes(base))
                  and report["status"]=="review_required"
                  and all(report[k] is False for k in ("art_approved","training_approved","runtime_promotion")),
                  "invalid base receipt")
    base_pixels=surface_integrity.read(base_raw,{**receipt,"color_space":"srgb"},
                                       key,size,surface_integrity.FORMATS["beauty"])
    return report,manifest,maps,base_raw,base_pixels,key


def build(request):
    validate(request)
    report,manifest,maps,base_raw,base_pixels,key=render_base(request["base"])
    size=manifest["size"][0]
    drawn=drawing_lab.preview({"scene":request["effects"]})
    effect_raw,effect_pixels=_read_effect(drawn,request["effects"],size)
    composite=compose(base_pixels,effect_pixels,request["placement"])
    payloads={"base":base_raw,"effects":effect_raw,"composite":encode(composite),
              "effect_coverage":encode(effect_pixels[...,3]),
              "composite_coverage":encode(composite[...,3])}
    result={"schema":RESULT,**FLAGS,"recipe_sha256":digest(json_bytes(request)),
            "size":[size,size],"origin":"top_left","placement":request["placement"],
            "composition":"source_over_srgb8","base_channel":key,"base_manifest":report,
            "effect_scene_sha256":drawn["scene_sha256"],
            "base_maps_scope":"base_only_unmodified_not_composite",
            "effect_maps_unavailable":["albedo","normal","height","camera_depth","emissive","part_ids","material_ids"],
            "channels":{k:_receipt(k,v,"L8" if k.endswith("_coverage") else "RGBA8")
                        for k,v in payloads.items()}}
    return result,payloads


def preview(request):
    report,payloads=build(request)
    return {"manifest":report,"recipe":request,
            "images":{k:{**report["channels"][k],"png_base64":base64.b64encode(v).decode("ascii")}
                      for k,v in payloads.items()}}


def example():
    from .. import drawing_fire, drawing_smoke
    base=surface_passes.example()
    base["scene"]["size"]=96
    flame={"schema":drawing_fire.SCHEMA,"prefix":"flame","origin":[48,78],
           "rise":[0,-1],"size":[24,38],"fuel":.85,"temperature":.75,
           "turbulence":.65,"tongues":3,"embers":3,"seed":42}
    smoke={"schema":drawing_smoke.SCHEMA,"prefix":"smoke","origin":[48,43],
           "drift":[.2,-1],"length":26,"radius":9,"spread":.7,
           "density":.55,"turbulence":.5,"dissipation":.8,
           "color":"#66717a","seed":42,"puffs":8}
    effects={"schema":drawing_lab.SCHEMA,"width":96,"height":96,
             "layers":[*drawing_smoke.make_layers(smoke),*drawing_fire.make_layers(flame)]}
    return {"schema":SCHEMA,"base":base,"effects":effects,"placement":"front"}
