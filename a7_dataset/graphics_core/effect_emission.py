"""Explicit emissive pigments and optional authored light proxies for effects."""
from copy import deepcopy
import base64

import numpy as np

from .. import drawing_lab
from ..batch import digest, json_bytes
from ..maps import encode
from . import effect_composition as bridge, scene, surface_lighting

SCHEMA = "A7_GRAPHICS_EFFECT_COMPOSITION_V2"
RESULT = "A7_GRAPHICS_EFFECT_COMPOSITION_PREVIEW_V2"


def capabilities():
    return {"schema":SCHEMA,"resultSchema":RESULT,
            "endpoint":"/api/v1/graphics-effect-emission-preview",
            "exampleEndpoint":"/api/v1/graphics-effect-emission-example",
            "available":bridge.capabilities()["available"],"sizeRange":[32,512],
            "emission":"declared_layer_pigment","lightProxy":"optional_authored_point",
            "maxLights":surface_lighting.MAX_LIGHTS,"persistent":False,"training":False}


def validate(request):
    scene.fields(request,("schema","base","effects","placement","emission"))
    scene.require(request["schema"]==SCHEMA,"invalid effect emission schema")
    bridge.validate({k:request[k] for k in ("base","effects","placement")} | {"schema":bridge.SCHEMA})
    layers={layer["id"]:layer for layer in request["effects"]["layers"]}
    emission=request["emission"]
    scene.require(isinstance(emission,dict) and emission.keys()<=layers.keys(),
                  "unknown emissive layer")
    count=0
    for ident,spec in emission.items():
        scene.fields(spec,("rgb","strength","light"))
        rgb=spec["rgb"]
        scene.require(isinstance(rgb,list) and len(rgb)==3 and
                      all(type(c) is int and 0<=c<=255 for c in rgb),"invalid emission RGB")
        scene.number(spec["strength"],0,1)
        light=spec["light"]
        if light is not None:
            scene.fields(light,("position","range","intensity"))
            p=light["position"]
            scene.require(isinstance(p,list) and len(p)==3,"invalid light position")
            for x in p:
                scene.number(x,-20,20)
            scene.number(light["range"],.01,40)
            scene.number(light["intensity"],0,8)
            scene.require(request["base"]["schema"]==surface_lighting.SCHEMA,
                          "point proxies require a lighting base")
            count+=1
    if count:
        scene.require(count+len(request["base"]["lighting"]["lights"])<=surface_lighting.MAX_LIGHTS,
                      "combined light budget exceeded")
    return request


def emission_scene(effects, declarations):
    """Keep exact shape, clips, alpha, ordering and AA; replace RGB only.

    Non-emitting foreground layers are black, so they attenuate the visible
    emission of underlying layers using the existing artistic source-over.
    """
    result=deepcopy(effects)
    for layer in result["layers"]:
        spec=declarations.get(layer["id"])
        rgb=(surface_lighting._srgb(surface_lighting._linear(spec["rgb"])*spec["strength"])
             if spec is not None else (0,0,0))
        color="#"+"".join(f"{int(v):02x}" for v in rgb)
        layer["fill"]=color
        if layer.get("gradient") is not None:
            for stop in layer["gradient"]["stops"]:
                stop["color"]=color
        if layer.get("stroke") is not None:
            layer["stroke"]["color"]=color
    return drawing_lab.validate(result)


def point_proxies(request):
    """Artistic sources, not a light transport solution or inferred depth."""
    layers={layer["id"]:layer for layer in request["effects"]["layers"]}
    lights=[]
    for ident,spec in sorted(request["emission"].items()):
        layer=layers[ident]
        proxy=spec["light"]
        if proxy is None or not layer["visible"] or not any(spec["rgb"]):
            continue
        intensity=proxy["intensity"]*spec["strength"]*layer["opacity"]
        if intensity>0:
            lights.append({"layer_id":ident,"light":{"kind":"point","rgb":spec["rgb"],
                          "intensity":intensity,"position":proxy["position"],"range":proxy["range"]}})
    return lights


def build(request):
    validate(request)
    return build_prepared(request,bridge.render_base(request["base"]))


def build_prepared(request,prepared):
    """Internal reuse of a validated base; caller validates the request."""
    report,manifest,maps,base_raw,base_pixels,key=prepared
    size=manifest["size"][0]
    effects=request["effects"]
    drawn=drawing_lab.preview({"scene":effects})
    effect_raw,effect_pixels=bridge._read_effect(drawn,effects,size)
    emissive_scene=emission_scene(effects,request["emission"])
    emissive_result=drawing_lab.preview({"scene":emissive_scene})
    emission_raw,emission_pixels=bridge._read_effect(emissive_result,emissive_scene,size)
    scene.require(np.array_equal(effect_pixels[...,3],emission_pixels[...,3]),
                  "emission coverage differs from effect")
    proxies=point_proxies(request)
    relit_raw=base_raw
    relit=base_pixels
    lighting_hash=None
    if proxies:
        settings=deepcopy(request["base"]["lighting"])
        settings["lights"].extend(p["light"] for p in proxies)
        relit=surface_lighting.shade(manifest,maps,settings)
        scene.require(np.array_equal(relit[...,3],base_pixels[...,3]),"relit coverage changed")
        relit_raw=encode(relit)
        lighting_hash=digest(json_bytes(settings))
    composite=bridge.compose(relit,effect_pixels,request["placement"])
    payloads={"base":base_raw,"base_relit":relit_raw,"effects":effect_raw,
              "effect_emissive":emission_raw,"composite":encode(composite),
              "effect_coverage":encode(effect_pixels[...,3]),
              "composite_coverage":encode(composite[...,3])}
    result={"schema":RESULT,**bridge.FLAGS,"recipe_sha256":digest(json_bytes(request)),
            "size":[size,size],"origin":"top_left","placement":request["placement"],
            "composition":"source_over_srgb8","base_channel":key,"base_manifest":report,
            "base_maps_scope":"base_only_unmodified_not_composite",
            "effect_scene_sha256":drawn["scene_sha256"],
            "emission_scene_sha256":emissive_result["scene_sha256"],
            "emission":{"encoding":"srgb8","strength_space":"linear_rgb",
                        "composition":"artistic_srgb_source_over",
                        "alpha":"effect_coverage","scope":"effect_only_before_base_occlusion",
                        "light_proxies":proxies,"relit_lighting_sha256":lighting_hash},
            "effect_maps_unavailable":["albedo","normal","height","camera_depth","part_ids","material_ids"],
            "channels":{k:bridge._receipt(k,v,"L8" if k.endswith("_coverage") else "RGBA8")
                        for k,v in payloads.items()}}
    return result,payloads


def preview(request):
    report,payloads=build(request)
    return {"manifest":report,"recipe":request,
            "images":{k:{**report["channels"][k],"png_base64":base64.b64encode(v).decode("ascii")}
                      for k,v in payloads.items()}}


def example():
    from .. import drawing_orb
    r=bridge.example()
    r["schema"]=SCHEMA
    surface=r["base"]
    r["base"]={"schema":surface_lighting.SCHEMA,"surface":surface,
               "lighting":{"ambient":{"rgb":[230,235,255],"intensity":.25},
                           "lights":[],"default_material":{"roughness":.55,"metallic":0,"specular":.5},
                           "materials":{"metal":{"roughness":.25,"metallic":.75,"specular":1}},
                           "exposure":0}}
    orb={"schema":drawing_orb.SCHEMA,"prefix":"orb","center":[72,26],"radius":11,
         "color":"#3cbbef","opacity":.85,"core":.8,"glow":0,
         "filaments":2,"seed":729,"light":[-1,-1]}
    r["effects"]["layers"].extend(drawing_orb.make_layers(orb))
    r["emission"]={
        "flame_body":{"rgb":[255,104,25],"strength":.65,"light":None},
        "flame_core":{"rgb":[255,209,90],"strength":1,
                      "light":{"position":[.5,.68,1.1],"range":1.25,"intensity":2}},
        "orb_body":{"rgb":[55,187,255],"strength":.5,"light":None},
        "orb_core":{"rgb":[150,230,255],"strength":1,
                    "light":{"position":[.75,.27,1.2],"range":1.1,"intensity":1.5}}}
    return r
