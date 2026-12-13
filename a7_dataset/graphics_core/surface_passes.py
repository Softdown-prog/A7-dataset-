"""Explicit opaque vector surfaces, with anti-aliased coverage and authored relief.

The original Graphics Scene V1 and its renderer are not modified.
"""
import base64
import copy
import math
import platform
import re

import numpy as np
import PIL
from PIL import Image

from .. import __version__
from ..batch import digest, json_bytes
from ..maps import encode
from ..render_passes import SCHEMA as PASS_SCHEMA, CHANNELS
from . import scene as contract, skia_backend, surface_relief, surface_texture

SCHEMA = "A7_GRAPHICS_SURFACES_V1"
RELIEF_SCHEMA = "A7_GRAPHICS_SURFACES_V2"
RELIEF_BACKEND = "skia-authored-surface-v2"
TEXTURE_SCHEMA = "A7_GRAPHICS_SURFACES_V3"
TEXTURE_BACKEND = "skia-authored-surface-v3"
BACKEND = "skia-authored-surface-v1"
GROUPS = ("regions", "clothing", "equipment")


def capabilities():
    try:
        version = skia_backend.load().__version__
    except ValueError:
        version = None
    return {"schema": SCHEMA, "passSchema": PASS_SCHEMA, "backend": BACKEND,
            "endpoint": "/api/v1/graphics-surface-passes-preview",
            "exampleEndpoint": "/api/v1/graphics-surface-example",
            "available": version is not None, "skiaVersion": version,
            "sizeRange": [32,1024], "heightModel": "plane",
            "supportedSchemas": [SCHEMA,RELIEF_SCHEMA,TEXTURE_SCHEMA],
            "textureExampleEndpoint": "/api/v1/graphics-texture-example",
            "textureModels": list(surface_texture.KINDS),
            "reliefExampleEndpoint": "/api/v1/graphics-relief-example",
            "reliefModels": list(surface_relief.KINDS), "maxReliefTerms": surface_relief.MAX_TERMS,
            "unavailable": ["camera_depth"], "persistent": False, "training": False}


def _name(value):
    contract.require(isinstance(value,str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}",value),
                     "invalid semantic identifier")


def _opaque(paint):
    contract.paint(paint)
    colors = [paint["rgba"]] if paint["kind"] == "solid" else [s["rgba"] for s in paint["stops"]]
    contract.require(all(c[3] == 255 for c in colors), "translucent paint not supported")


def _rgb(value):
    contract.require(isinstance(value,list) and len(value)==3 and
                     all(type(v) is int and 0<=v<=255 for v in value), "invalid RGB")


def validate(request):
    contract.fields(request,("schema","scene","height_range","surfaces"))
    contract.require(request["schema"] in (SCHEMA,RELIEF_SCHEMA,TEXTURE_SCHEMA),"invalid surface contract")
    scene = contract.validate(request["scene"])
    interval = request["height_range"]
    contract.require(isinstance(interval,list) and len(interval)==2,"expected height_range")
    lo,hi = [contract.number(v,-10,10) for v in interval]
    contract.require(hi-lo>=1e-6,"invalid height_range")
    surfaces = request["surfaces"]
    contract.require(isinstance(surfaces,dict) and set(surfaces)=={l["id"] for l in scene["layers"]},
                     "surface declaration required for every layer")
    for layer in scene["layers"]:
        contract.require(layer["kind"]=="path" and layer["opacity"] in (0,1),
                         "only opaque path layers supported")
        spec = surfaces[layer["id"]]
        required = ("material","albedo_fill","albedo_stroke","height","emission")
        if request["schema"] == TEXTURE_SCHEMA:
            required += ("texture",)
        contract.fields(spec,required,("groups",))
        if request["schema"] == TEXTURE_SCHEMA:
            surface_texture.validate(spec["texture"])
        _name(spec["material"])
        for original,pigment in ((layer["fill"],spec["albedo_fill"]),
                                 (None if layer["stroke"] is None else layer["stroke"]["paint"],
                                  spec["albedo_stroke"])):
            contract.require((original is None)==(pigment is None),"albedo geometry must match beauty")
            if original is not None:
                _opaque(original)
                _opaque(pigment)
        height = spec["height"]
        if request["schema"] in (RELIEF_SCHEMA,TEXTURE_SCHEMA):
            surface_relief.validate(height,(lo,hi))
        else:
            contract.fields(height,("offset","gradient"))
            offset = contract.number(height["offset"],-10,10)
            grad = height["gradient"]
            contract.require(isinstance(grad,list) and len(grad)==2,"invalid height gradient")
            dx,dy = [contract.number(v,-10,10) for v in grad]
            # Bound the entire canvas, so no visible sample is silently clipped.
            contract.require(all(lo<=offset+dx*x+dy*y<=hi for x in (0,1) for y in (0,1)),
                             "height plane exceeds declared range")
        emission = spec["emission"]
        contract.fields(emission,("rgb","strength"))
        _rgb(emission["rgb"])
        contract.number(emission["strength"],0,1)
        groups = spec.get("groups",{})
        contract.fields(groups,(),GROUPS)
        for name in groups.values():
            _name(name)
    return request


def _emission(spec):
    rgb = np.asarray(spec["rgb"],dtype=np.float64)/255
    linear = np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)*spec["strength"]
    srgb = np.where(linear<=.0031308,12.92*linear,1.055*linear**(1/2.4)-.055)
    return tuple(int(v) for v in np.rint(np.clip(srgb,0,1)*255))


def build(request):
    validate(request)
    scene,surfaces = request["scene"],request["surfaces"]
    size = scene["size"]
    textured = request["schema"] == TEXTURE_SCHEMA
    curved = request["schema"] in (RELIEF_SCHEMA,TEXTURE_SCHEMA)
    lo,hi = request["height_range"]
    skia = skia_backend.load()
    beauty = Image.new("RGBA",(size,size))
    albedo = Image.new("RGBA",(size,size))
    emission = Image.new("RGBA",(size,size))
    ids = np.zeros((size,size),dtype=np.uint8)
    strongest = np.zeros((size,size),dtype=np.float64)
    height_map = np.zeros((size,size),dtype=np.uint16)
    normals = np.zeros((size,size,4),dtype=np.uint8)
    material_ids = np.zeros_like(ids)
    axis = (np.arange(size,dtype=np.float64)+.5)/size
    materials = {name:i+1 for i,name in enumerate(sorted({s["material"] for s in surfaces.values()}))}
    parts,groups = [],{}
    for code,layer in enumerate(scene["layers"],1):
        spec = surfaces[layer["id"]]
        material = materials[spec["material"]]
        parts.append({"code":code,"id":layer["id"],"material_code":material})
        for family,name in spec.get("groups",{}).items():
            groups.setdefault(family,{}).setdefault(name,[]).append(code)
        if not layer["visible"] or layer["opacity"]==0:
            continue
        pigment = copy.deepcopy(layer)
        pigment["fill"] = spec["albedo_fill"]
        if pigment["stroke"] is not None:
            pigment["stroke"]["paint"] = spec["albedo_stroke"]
        with skia_backend.rasterize(skia,layer,size) as image, \
                skia_backend.rasterize(skia,pigment,size) as color:
            alpha = np.array(image.getchannel("A"))
            if not np.array_equal(alpha,np.array(color.getchannel("A"))):
                raise ValueError("beauty and albedo coverage mismatch")
            beauty.alpha_composite(image)
            if textured and spec["texture"] is not None and spec["texture"]["strength"]:
                with Image.fromarray(surface_texture.apply(np.asarray(color),spec["texture"])) as pigmented:
                    albedo.alpha_composite(pigmented)
            else:
                albedo.alpha_composite(color)
            with Image.new("RGBA",(size,size),(*_emission(spec["emission"]),255)) as glow:
                glow.putalpha(image.getchannel("A"))
                emission.alpha_composite(glow)
        # Every previous visible contribution is attenuated by the same factor.
        # Keep the largest individual source-over contribution; ties favor front.
        a = alpha.astype(np.float64)/255
        strongest *= 1-a
        chosen = (a>0) & (a>=strongest)
        strongest[chosen] = a[chosen]
        ids[chosen] = code
        material_ids[chosen] = material
        height = spec["height"]
        if curved:
            # Evaluate only winning pixels; no full-scene field for each term.
            ys,xs = np.nonzero(chosen)
            z,zx,zy = surface_relief.evaluate(height,axis[xs],axis[ys])
            if np.any(z<lo-1e-10) or np.any(z>hi+1e-10):
                raise ValueError("sampled relief exceeds validated interval")
            height_map[chosen] = np.rint(np.clip((z-lo)/(hi-lo),0,1)*65535).astype(np.uint16)
            normals[chosen,:3] = surface_relief.normal_bytes(zx,zy)
        else:
            dx,dy = height["gradient"]
            z = height["offset"] + dx*axis[None,:] + dy*axis[:,None]
            height_map[chosen] = np.rint(np.clip((z[chosen]-lo)/(hi-lo),0,1)*65535).astype(np.uint16)
            n = np.asarray([-dx,-dy,1.])
            n /= np.linalg.norm(n)
            normals[chosen,:3] = np.rint((n+1)*127.5).astype(np.uint8)
    coverage = np.array(beauty.getchannel("A"))
    if not np.array_equal(ids>0,coverage>0):
        raise ValueError("surface ownership mismatch")
    normals[...,3] = coverage
    for image in (albedo,emission):
        if not np.array_equal(coverage,np.array(image.getchannel("A"))):
            raise ValueError("pass coverage mismatch")
    bbox = beauty.getchannel("A").getbbox()
    arrays = {"beauty":np.asarray(beauty),"albedo":np.asarray(albedo),
              "emissive":np.asarray(emission),"normal":normals,"height":height_map,
              "coverage":coverage,"part_ids":ids,"material_ids":material_ids}
    payloads = {key:encode(value) for key,value in arrays.items()}
    for image in (beauty,albedo,emission):
        image.close()
    manifest = {"schema":PASS_SCHEMA,"backend":TEXTURE_BACKEND if textured else RELIEF_BACKEND if curved else BACKEND,
                "environment":{"generator":__version__,"python":platform.python_version(),
                               "numpy":np.__version__,"pillow":PIL.__version__,"skia":skia.__version__},
                "recipe_sha256":digest(json_bytes(request)),
                "scene_sha256":digest(json_bytes(scene)),
                "size":[size,size],"origin":"top_left","pivot":None,"direction":"front","frame":0,
                "crop":[0,0,size,size],"alpha_bbox":list(bbox) if bbox else None,
                "coverage":"antialiased_opaque_paths",
                "ownership":"largest_visible_source_over_contribution_front_tie",
                "normal":{"space":"projected_canvas","axes":["right","down","toward_camera"],
                          "encoding":"(n+1)/2","source":"analytic_relief_derivatives" if curved else "declared_height_plane"},
                "height":{"range":[lo,hi],"units":"normalized_canvas","encoding":"uint16_unorm",
                          "meaning":"authored_local_relief_not_camera_depth"},
                "emission":{"source":"declared_tint_times_linear_strength",
                            "composition":"srgb_source_over_at_antialiased_edges"},
                "parts":parts,"materials":[{"name":n,"code":c} for n,c in materials.items()],
                "mask_groups":groups,"status":"review_required","art_approved":False,
                "training_approved":False,"runtime_promotion":False,"channels":{}}
    if curved:
        manifest["surface_schema"] = request["schema"]
        manifest["height"]["model"] = "plane_plus_compact_relief"
    if textured:
        manifest["texture"] = {"model":"original_seeded_pigment_v1",
                               "sampling":"four_subpixel_samples_with_approximate_detail_attenuation",
                               "blend":"linear_rgb_before_source_over",
                               "layers":{ident:{"kind":spec["texture"]["kind"],
                                                "detail_weight":surface_texture.detail_weight(spec["texture"],size)}
                                         for ident,spec in surfaces.items() if spec["texture"] is not None}}
    for key,(fmt,space) in CHANNELS.items():
        entry = {"available":key in payloads,"format":fmt,"color_space":space}
        if key in payloads:
            raw = payloads[key]
            entry.update(path=key+".png",bytes=len(raw),sha256=digest(raw))
        else:
            entry["reason"]="no_camera_projection_or_zbuffer_in_vector_scene"
        manifest["channels"][key]=entry
    return manifest,payloads


def preview(request):
    from .surface_integrity import validate as validate_maps
    manifest,payloads = build(request)
    validate_maps(manifest,payloads)
    return {"manifest":manifest,"recipe":request,
            "images":{k:{"png_base64":base64.b64encode(v).decode("ascii")} for k,v in payloads.items()}}


def example():
    """Original opaque three-facet crystal and metal setting; independent study."""
    from .examples import layer, solid, linear
    outer = [["M",.5,.10],["L",.83,.35],["L",.72,.78],["L",.5,.92],
             ["L",.28,.78],["L",.17,.35],["Z"]]
    left = [["M",.5,.22],["L",.29,.40],["L",.5,.79],["Z"]]
    right = [["M",.5,.22],["L",.71,.40],["L",.5,.79],["Z"]]
    rune = [["M",.5,.43],["L",.54,.5],["L",.5,.58],["L",.46,.5],["Z"]]
    layers = [layer("setting",outer,linear([.2,.2],[.8,.8],[[190,210,225,255],[55,70,85,255]])),
              layer("gem_left",left,solid(68,200,215)),
              layer("gem_right",right,solid(22,108,155)),
              layer("rune",rune,solid(170,255,245))]
    def surface(material,pigment,offset,gradient,emission,group):
        return {"material":material,"albedo_fill":solid(*pigment),"albedo_stroke":None,
                "height":{"offset":offset,"gradient":gradient},
                "emission":{"rgb":[110,245,220],"strength":emission},
                "groups":{"equipment":group}}
    return {"schema":SCHEMA,"scene":{"schema":contract.SCHEMA,"size":256,"layers":layers},
            "height_range":[0,1],
            "surfaces":{"setting":surface("metal",[120,145,165],.1,[0,0],0,"shield"),
                        "gem_left":surface("crystal",[38,155,180],.15,[.5,0],0,"shield"),
                        "gem_right":surface("crystal",[38,155,180],.65,[-.5,0],0,"shield"),
                        "rune":surface("magic",[130,205,200],.5,[0,0],.8,"enchantment")}}


def relief_example():
    """Original garment study; painted beauty stays independent from relief."""
    from .examples import layer, solid, linear
    tunic = [["M",.34,.16],["Q",.5,.23,.66,.16],["L",.9,.32],
             ["L",.78,.48],["L",.68,.42],["Q",.68,.67,.79,.88],
             ["Q",.5,.96,.21,.88],["Q",.32,.67,.32,.42],
             ["L",.22,.48],["L",.1,.32],["Z"]]
    belt = [["M",.32,.54],["Q",.5,.57,.68,.54],["L",.69,.61],
            ["Q",.5,.64,.31,.61],["Z"]]
    clasp = [["M",.5,.53],["Q",.56,.53,.56,.59],["Q",.56,.65,.5,.65],
             ["Q",.44,.65,.44,.59],["Q",.44,.53,.5,.53],["Z"]]
    layers = [layer("cloth",tunic,linear([.1,.2],[.85,.9],[[142,63,76,255],[69,25,46,255]])),
              layer("belt",belt,solid(74,45,36)),
              layer("clasp",clasp,solid(201,158,73))]
    def term(kind,center,radii,angle,amplitude,frequency=None):
        value = {"kind":kind,"center":center,"radii":radii,
                 "angle_deg":angle,"amplitude":amplitude}
        if frequency is not None:
            value.update(frequency=frequency,phase=0)
        return value
    def surface(material,rgb,offset,terms,group):
        return {"material":material,"albedo_fill":solid(*rgb),"albedo_stroke":None,
                "height":{"offset":offset,"gradient":[0,0],"relief":terms},
                "emission":{"rgb":[0,0,0],"strength":0},"groups":group}
    return {"schema":RELIEF_SCHEMA,"scene":{"schema":contract.SCHEMA,"size":256,"layers":layers},
            "height_range":[0,1],"surfaces":{
                "cloth":surface("fabric",[117,40,60],.30,[
                    term("dome",[.5,.38],[.28,.35],0,.10),
                    term("fold",[.5,.73],[.27,.25],0,.045,2),
                    term("fold",[.25,.33],[.13,.12],35,.025,2),
                    term("fold",[.75,.33],[.13,.12],-35,.025,2)],{"clothing":"tunic"}),
                "belt":surface("leather",[92,58,38],.48,[
                    term("dome",[.5,.58],[.24,.055],0,.035)],{"clothing":"belt"}),
                "clasp":surface("metal",[177,132,58],.60,[
                    term("dome",[.5,.59],[.06,.06],0,.09),
                    term("ripple",[.5,.59],[.05,.05],0,.008,2)],{"equipment":"clasp"})}}


def texture_example():
    """Seven original material swatches, not a validated game asset."""
    from .examples import layer,solid
    layers,surfaces = [],{}
    for i,kind in enumerate(surface_texture.KINDS):
        x = .04+(i%4)*.24
        y = .08+(i//4)*.44
        w,h,r = .20,.35,.025
        path = [["M",x+r,y],["L",x+w-r,y],["Q",x+w,y,x+w,y+r],
                ["L",x+w,y+h-r],["Q",x+w,y+h,x+w-r,y+h],
                ["L",x+r,y+h],["Q",x,y+h,x,y+h-r],["L",x,y+r],
                ["Q",x,y,x+r,y],["Z"]]
        texture = surface_texture.preset(kind,729+i)
        texture["origin"] = [x,y]
        rgb = [round((a+b)/2) for a,b in zip(texture["low_rgb"],texture["high_rgb"])]
        layers.append(layer(kind,path,solid(*rgb)))
        surfaces[kind] = {"material":kind,"albedo_fill":solid(*rgb),"albedo_stroke":None,
                         "height":{"offset":.2,"gradient":[0,0],"relief":[]},
                         "emission":{"rgb":[0,0,0],"strength":0},
                         "texture":texture}
    return {"schema":TEXTURE_SCHEMA,"scene":{"schema":contract.SCHEMA,"size":512,"layers":layers},
            "height_range":[0,1],"surfaces":surfaces}
