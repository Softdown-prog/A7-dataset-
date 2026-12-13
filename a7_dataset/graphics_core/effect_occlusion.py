"""Authored, per-visible-part occlusion of a complete translucent effect.

Not a z-buffer, shadow solver or reconstruction of hidden surfaces.
"""
import base64

import numpy as np

from ..batch import digest, json_bytes
from ..maps import encode
from . import effect_composition as bridge, effect_emission as emission
from . import scene, surface_lighting, surface_integrity

SCHEMA = "A7_GRAPHICS_EFFECT_COMPOSITION_V3"
RESULT = "A7_GRAPHICS_EFFECT_COMPOSITION_PREVIEW_V3"


def capabilities():
    return {"schema":SCHEMA,"resultSchema":RESULT,
            "endpoint":"/api/v1/graphics-effect-occlusion-preview",
            "exampleEndpoint":"/api/v1/graphics-effect-occlusion-example",
            "available":bridge.capabilities()["available"],"sizeRange":[32,512],
            "mode":"authored_visible_part_order","defaultPlacement":["front","behind"],
            "depthTest":False,"persistent":False,"training":False}


def validate(request):
    scene.fields(request,("schema","composition","part_placement"))
    scene.require(request["schema"]==SCHEMA,"invalid effect occlusion schema")
    composition=emission.validate(request["composition"])
    base=request["composition"]["base"]
    surface=base["surface"] if base["schema"]==surface_lighting.SCHEMA else base
    # Explicit part names refer to the same layer IDs that populate the native
    # surface manifest. Hidden parts may be declared but cannot own a pixel.
    rules=request["part_placement"]
    scene.require(isinstance(rules,dict) and rules.keys()<=surface["surfaces"].keys()
                  and all(v in ("front","behind") for v in rules.values()),
                  "unknown part or invalid placement")
    return request


def behind_mask(part_ids, coverage, parts, default, overrides):
    """Use the existing categorical winner, not brightness or authored height."""
    scene.require(default in ("front","behind"),"invalid default placement")
    scene.require(isinstance(part_ids,np.ndarray) and isinstance(coverage,np.ndarray)
                  and part_ids.dtype==coverage.dtype==np.uint8
                  and part_ids.ndim==2 and part_ids.shape==coverage.shape
                  and np.array_equal(part_ids>0,coverage>0),"unaligned part ownership")
    legend=surface_integrity.legend(parts,"id")
    names={p["id"] for p in legend.values()}
    scene.require(isinstance(overrides,dict) and overrides.keys()<=names
                  and all(v in ("front","behind") for v in overrides.values()),
                  "invalid part placement")
    known=np.zeros(256,dtype=bool)
    known[0]=True
    lut=np.zeros(256,dtype=bool)
    for code,part in legend.items():
        known[code]=True
        lut[code]=overrides.get(part["id"],default)=="behind"
    scene.require(known[part_ids].all(),"unknown visible part ID")
    # Retain the default order outside the base too: two fully transparent
    # pixels may still carry different RGB bytes in the native images.
    lut[0]=default=="behind"
    return lut[part_ids]


def composite_parts(base, effects, emissive, behind):
    """Select between two valid source-over orders; do not double-apply alpha.

    Visible effect alpha is its source-over contribution, NOT a new layer
    that can be pasted over the original base to reproduce this composite.
    """
    scene.require(isinstance(emissive,np.ndarray) and isinstance(effects,np.ndarray)
                  and emissive.dtype==effects.dtype==np.uint8
                  and emissive.ndim==3 and emissive.shape==effects.shape
                  and emissive.shape[2]==4
                  and np.array_equal(emissive[...,3],effects[...,3]),
                  "unaligned effect emission")
    scene.require(isinstance(behind,np.ndarray) and behind.dtype==np.bool_
                  and behind.shape==effects.shape[:2],"invalid ordering mask")
    front=bridge.compose(base,effects,"front")
    back=bridge.compose(base,effects,"behind")
    composite=np.where(behind[...,None],back,front)
    occluder=np.where(behind,base[...,3],0).astype(np.uint8)
    # uint32 avoids overflow, nearest integer quantization.
    a=effects[...,3].astype(np.uint32)
    visible=((a*(255-occluder.astype(np.uint32))+127)//255).astype(np.uint8)
    visible_emissive=emissive.copy()
    visible_emissive[...,3]=visible
    visible_emissive[visible==0,:3]=0
    return composite,occluder,visible,visible_emissive


def build(request):
    validate(request)
    return build_prepared(request,bridge.render_base(request["composition"]["base"]))


def build_prepared(request,prepared):
    """Internal path for validated compositions with an immutable base."""
    comp=request["composition"]
    _,manifest,native,_,_,_=prepared
    report,payloads=emission.build_prepared(comp,prepared)
    size=manifest["size"][0]
    def read(key):
        raw=payloads[key]
        return surface_integrity.read(raw,report["channels"][key],key,size,
                                      surface_integrity.FORMATS["beauty"])
    ids=surface_integrity.read(native["part_ids"],manifest["channels"]["part_ids"],
                              "part_ids",size,surface_integrity.FORMATS["part_ids"])
    coverage=surface_integrity.read(native["coverage"],manifest["channels"]["coverage"],
                                   "coverage",size,surface_integrity.FORMATS["coverage"])
    base=read("base_relit")
    effects=read("effects")
    emissive=read("effect_emissive")
    scene.require(np.array_equal(base[...,3],coverage),"relit/base coverage mismatch")
    selected=behind_mask(ids,coverage,manifest["parts"],comp["placement"],request["part_placement"])
    composite,occluder,visible,visible_emissive=composite_parts(base,effects,emissive,selected)
    payloads.update(composite=encode(composite),
                    composite_coverage=encode(composite[...,3]),
                    occluder_coverage=encode(occluder),
                    visible_effect_coverage=encode(visible),
                    visible_effect_emissive=encode(visible_emissive))
    # V2's uniform composite is not exposed as V3's output receipt.
    result={**report,"schema":RESULT,"recipe_sha256":digest(json_bytes(request)),
            "source_composition_sha256":report["recipe_sha256"],
            "occlusion":{"mode":"authored_visible_part_order","default":comp["placement"],
                         "part_placement":request["part_placement"],
                         "ownership":manifest["ownership"],
                         "part_ids_sha256":manifest["channels"]["part_ids"]["sha256"],
                         "base_coverage_sha256":manifest["channels"]["coverage"]["sha256"],
                         "edge_policy":"dominant_part_then_native_coverage",
                         "visible_effect_alpha":"effect_alpha_times_one_minus_selected_base_alpha",
                         "light_proxies_occluded":False,
                         "visible_emission_scope":"effect_only_not_combined_base_emission"},
            "channels":{k:bridge._receipt(k,v,"L8" if k.endswith("_coverage") else "RGBA8")
                        for k,v in payloads.items()}}
    return result,payloads


def preview(request):
    report,payloads=build(request)
    return {"manifest":report,"recipe":request,
            "images":{k:{**report["channels"][k],"png_base64":base64.b64encode(v).decode("ascii")}
                      for k,v in payloads.items()}}


def example():
    comp=emission.example()
    # The central crystal hides the flame while its metal frame remains
    # behind the effect. No implicit relation to the light's Z position.
    return {"schema":SCHEMA,"composition":comp,
            "part_placement":{"gem_left":"behind","gem_right":"behind","rune":"behind"}}
